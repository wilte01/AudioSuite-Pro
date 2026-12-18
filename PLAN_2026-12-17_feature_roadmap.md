# PLAN — Feature parity roadmap `3.6.0` to `4.0.0`

**Status:** `[ ]` **OPEN.** Drafted 2026-12-17 against `3.5.1`; revised the same day after a validation pass of every work package against the `3.5.1` tree; manual-check availability notes updated 2026-12-18 (D15).

**Baseline and drift check.** Every file, symbol and frozen list marked as existing below was read in the tree on 2026-12-17. Items marked **NEW** do not exist yet. If an existing name below is missing or different when its WP starts, that is drift: record it in the Decision Log and update the WP before editing. Do not assume a later release changed an earlier WP's baseline without checking.

**Scope.** This plan delivers the audit's 8 priority items and addresses the 12 weakness areas as mapped in section 2. Where an audit sub-item is not delivered, it appears in section 3 with a reason and a follow-up. The plan no longer claims to cover "all" of every weakness area. Each WP is written so that it can be completed on its own; two items are gated by a short spike with a stated fallback.

**Status legend:** `[ ]` not started · `[~]` in progress · `[x]` done (gate green, guides built) · `[!]` blocked. Update the table row and the WP heading as work lands, and record each decision or defect in the Decision Log.

| WP | Release | Title | Status | Size | Platform |
|---|---|---|---|---|---|
| WP-1 | 3.6.0 | Waveform Editor (NEW tool) | `[x]` | XL | Portable core |
| WP-2 | 3.6.0 | Spectral Repair: multiple regions and harmonic repair | `[ ]` | L | Portable core |
| WP-3 | 3.6.0 | Restoration multi-mode chain | `[ ]` | L | Portable core |
| WP-4 | 3.6.0 | Converter controls | `[ ]` | M | Portable core |
| WP-5 | 3.7.0 | Denoise engine choice (gated engine spike) | `[ ]` | S + M | Portable core |
| WP-6 | 3.7.0 | Stem Separator breadth | `[ ]` | M | Portable core |
| WP-7 | 3.7.0 | WMA/ASF tags and extended Tag Editor | `[ ]` | L | Portable core |
| WP-8 | 3.8.0 | Discogs/MusicBrainz lookup and TFU rules | `[ ]` | L | Portable core |
| WP-9 | 3.8.0 | CD Ripper archival | `[ ]` | L | **Windows-only** |
| WP-10 | 3.9.0 | Key, BPM, mood and DJ export | `[ ]` | L | Portable core |
| WP-11 | 3.9.0 | Loudness and R128 | `[ ]` | M | Portable core |
| WP-12 | 4.0.0 | CLI parity and undo safety (watcher gated) | `[ ]` | M (+ gated L) | Portable core |

**Sizes (indicative, not a promise):** S = up to 1 week, M = 2–3 weeks, L = 4–6 weeks, XL = more than 6 weeks. Spikes are capped at 3 working days.

**Order and timebox:** `3.6.0` Editing → `3.7.0` Separation, denoise and tags → `3.8.0` Metadata and ripping → `3.9.0` Analysis and loudness → `4.0.0` Automation safety. One release per phase, one WP at a time within a phase. Within 3.6.0, WP-1 precedes WP-2 (WP-2 uses WP-1's time-selection model). Within 3.8.0, WP-8 precedes WP-9 (WP-9 uses WP-8's Discogs provider). Within 3.7.0, WP-7 precedes WP-10 (WP-10 uses WP-7's custom-field writer).

**Governing scope:** this plan owns every module and tool touched by the work packages below. A defect found while a WP runs is fixed in the same change. A new feature request goes to a new plan or to `PLAN_suggestions.md`.

**Read with:** `AGENTS.md` (*The Gate*, *Test File Naming*, *Shared Implementations First*, *Documentation Formats*, *Change History Follows Its Audience*, *User Guides Follow the Change*, *Registering a New Tool*).

---

## 1. Rules for every WP

- **Gate:** `compileall`, `ruff check`, `ruff format --check`, bare `mypy .`, bandit (0 High/0 Medium), bare `pytest`. No skip, `xfail` or `type: ignore` to force green. Update `tests/data/skip_budget.json` only with a new reason.
- **Audio proof:** decode each output and measure length, rate, depth, channels, RMS or LUFS, true peak and tags. Never trust internal read-back. Prove a dry run by asserting no file, tag or audio write and a DONE report.
- **Tests:** `<pkg>/tests/test_<module>.py`; root `tests/` only for cross-cutting locks. Update frozen lists in `test_tool_plugin`, `test_app_state`, `test_runner`, `test_callback_payload_contract`, `test_completion_seam`, `test_suite_app_contract` and `test_guide_resolution`. A new tool follows the 12-point checklist in `AGENTS.md`.
- **Shared code:** one implementation in `audio_suite_shared` for formats, FFmpeg, config, undo and naming. Preferences use `suite_config`. Extend `test_shared_code_reuse` allowlists only with a reviewed reason.
- **UI:** keep the GUI callback contract, run-report and View Log rules, logging split and Tk cleanup rules. Use shared helpers in the Master Driver rather than a second path.
- **Docs and history:** edit guide Markdown, then run `python utilities/build_user_guides.py <module>`. Update `CLI_Commands_Reference.md`, Sphinx pages, README and docs indexes, and the generated platform matrix with their scripts. Each user-visible WP adds a plain-English, British-spelling bullet under the right Keep a Changelog heading in `CHANGELOG.md`. Developer-only work goes to `TECHNICAL_CHANGELOG.md`. Cut releases with `utilities/release.py`.
- **Platform:** all WPs are Portable core except WP-9. **Windows-only, now and after this plan:** CD Ripper (all of WP-9), `.pyw` launchers and `icacls` key hardening. No new Windows-only code. Non-Windows paths are tested under a patched `sys.platform`. New CLI commands join `posix-smoke`.
- **Dependencies:** keep the current required install. New models or libraries go behind the existing `ml` extra and on-demand installer, or are a package already present in the lock that is declared explicitly (WP-6 `soundfile`). Missing models or engines fail with a named message, never a crash.
- **Close a WP:** mark its table row `[x]`, add a verification line (date, gate result, guide build result), and record any deferred part in section 3 with a dated Decision Log entry. A gated WP that hits its fallback is still complete; record the spike evidence.

---

## 2. Traceability: audit to plan

| Audit weakness area | Where addressed | Not delivered here (see section 3) |
|---|---|---|
| 1. No waveform editing or preview | WP-1: waveform editor, selection, edits, undo, A/B preview | Multitrack, Refinery stage preview |
| 2. Spectral repair is basic | WP-2: multiple regions, harmonic repair, before/after preview; undo already exists | Freehand/lasso, transient-aware tools, batch presets |
| 3. Restoration modules are narrow and isolated | WP-3: ordered chain, per-stage report, presets, auto-diagnosis | New modules (de-plosive, de-bleed, de-wind, mouth-click), manual profiles |
| 4. Noise reduction has a lossless gap | WP-5: engine choice; new engine gated by spike | AI music denoise if no engine passes; training |
| 5. Stem separation is behind | WP-6: `htdemucs_6s`, two-stem mode, WAV/FLAC and rate/depth choice | Automatic CUDA PyTorch install (guide note only) |
| 6. Tag coverage holes | WP-7: ASF/WMA handler; Tag Editor gains `disc`, artwork, lyrics, multi-value and custom fields | ID3 version selector, raw frame table |
| 7. Metadata lookup and rule automation | WP-8: Discogs and MusicBrainz text lookup, candidates, apply; TFU templates and conditions. WP-9 consumes Discogs for CD metadata | — |
| 8. CD ripping not archival | WP-9: pregap/HTOA, CD-TEXT, CTDB, read modes, test-and-copy, logs, Discogs candidates | One-pass multi-format encoding |
| 9. Converter lacks fine control | WP-4: bitrate/VBR/CBR, resampler choice, stream copy, artwork, overwrite rules | Downmix, APE/MPC/DSF output, video audio extraction |
| 10. Analysis is narrow | WP-10: key/BPM confidence and tags, shared Camelot, Rekordbox XML (also read by Engine DJ), explicit mood model | Beat grid/downbeat/cue points, stronger/trained models, fake-lossless scan |
| 11. Loudness and QC split | WP-11: Opus R128 tags, read-back, one loudness measurement for Refinery and QC | Standalone LRA/clipping report in ReplayGain Analyzer |
| 12. Headless coupling and undo gaps | WP-12: explicit CLI for saved preferences, undo for duplicate delete/stub, ASX source removal and Audio Normalizer, snapshot-or-refuse; watcher gated by spike | JSON-lines streaming, resumable jobs |

**Audit priority order check:** 1→WP-7, 2→WP-9, 3→WP-2+WP-3, 4→WP-6, 5→WP-5 (gated), 6→WP-4 (partial; see section 3), 7→WP-10+WP-11 (fake-lossless scan deferred), 8→WP-1.

---

## 3. Deferred or not in this plan

Each item below is deliberately outside the WPs. It is not a hidden gap.

| Item | Source | Reason | Follow-up |
|---|---|---|---|
| Multitrack timeline; live Refinery stage preview | Audit weakness 1 | Not in the 8 priorities; WP-1 stays a single-file waveform editor with edit A/B preview | New plan if requested |
| Spectral Repair freehand/lasso, transient-aware selection, batch repair presets | Audit weakness 2 | Multi-region and harmonic repair are the scoped upgrade; the rest needs new UI and fixture work | Follow-up plan |
| New restoration modules (de-plosive, de-bleed, de-wind, mouth-click); manual noise/reverb profiles | Audit weakness 3 | Each is new DSP research and tuning; none is in the 8 priorities | Follow-up plan |
| Converter channel downmix; APE, MPC and DSF output; video-file audio extraction | Audit weakness 9, priority 6 | `FORMAT_MATRIX` marks APE/MPC/DSF `writable=False` (no encoder in the supported FFmpeg set); downmix and video extraction are policy and scope changes | Follow-up plan |
| Automatic CUDA PyTorch install for Stem Separator | Audit weakness 5 | CUDA wheels are platform- and driver-specific; device detection and a CUDA-refusal report already exist | Guide note in WP-6 |
| Tag Editor ID3v1/ID3v2.3/ID3v2.4 version selector; raw format-native frame table | Audit weakness 6 | Changing tag version rewrites frames; custom fields and multi-value cover the common need without that risk | Follow-up plan |
| CD Ripper one-pass multi-format encoding | Audit weakness 8 | Encoders run one format per rip today; multi-format output is a pipeline change outside archival integrity | Follow-up plan |
| Beat grid, downbeat, phrase and cue-point detection; trained key/mood models; fake-lossless/cutoff scanner | Audit weakness 10 | Each is a new tool with its own corpus; no labelled corpus exists for a fake-lossless false-positive rate | Follow-up plan (needs committed corpus) |
| Standalone loudness report (LRA, clipping, true peak columns) in ReplayGain Analyzer | Audit weakness 11 | WP-11 delivers R128 tags and one measurement; a new report surface is outside priority 7 | Follow-up plan |
| JSON-lines streaming for async batches; resumable jobs | Audit weakness 12 | Cross-tool output and state model; none of the 8 priorities names it | Follow-up plan |
| Watch folder (if WP-12 Part C spike finds no safe per-file dispatch) | Audit weakness 12 | CLI commands take folders, not files; a folder re-run per new file would repeat work | Recorded in WP-12 Decision Log; split to a follow-up plan |
| A music-preserving neural denoise engine (if WP-5 spike finds none) | Audit weakness 4, priority 5 | No open-source engine with float I/O, a compatible licence and Python 3.11+ Windows wheels was confirmed by the 2026-12-17 survey | Revisit when a candidate exists |

---

## 4. Work packages

### WP-1 Waveform Editor — `3.6.0`, NEW tool, Portable core, XL — `[x]`

**Current state (validated 3.5.1):** no `waveform_editor` package. `audio_suite_shared/audio_playback.py` provides A/B audition and an original-snapshot helper. `spectral_repair/core/selection.py` has `TimeFreqSelection` and is the only editor with a selection model. `spectral_viewer` draws spectrograms with the matplotlib toolbar and has no selection. There is no sample-domain edit engine in `audio_suite_shared`.

**Change:**
- **NEW** `audio_suite_shared/waveform_edits.py` (pure, numpy only): operations on `(channels, samples)` float arrays at the source rate: crop to selection, delete selection, copy/paste insert (in-window clipboard), fade in/out (linear and equal-power), gain (dB) and peak normalise. Each operation returns a new buffer and an `EditReport` (duration, sample count, peak dBFS, RMS dB) and never mutates its input. Undo/redo is an in-memory list of buffers bounded to 50 steps (same shape as `spectral_repair/core/undo.py::EditHistory`).
- **NEW** `audio_suite_shared/trace_selection.py`: `TimeSelection(start_frame, end_frame, total_frames)` with clamp, expand, contract and validate. The waveform editor and Spectral Viewer's read-only time selection use it; `TimeFreqSelection` delegates its time-bound checks to it so both editors agree.
- **NEW** `waveform_editor` tool: Tk waveform canvas per channel with zoom and play-from-pointer, edit actions, undo/redo, A/B preview with level match through `audio_playback`, Save As (WAV or FLAC at source rate and depth) and Save over the original (only inside an undo batch: full-file snapshot with `record_audio_overwrite_snapshot`). Dry-run preview writes nothing. Register per the AGENTS.md checklist: manifest, card, `arg_builder`, app state, CLI command with `--json` and schema, guide, `guide_to_program`, testpaths/coverage, `posix-smoke`, README tool count.
- **Spectral Viewer:** time-range readout and "Open in Waveform Editor" for the loaded file. No spectral edits in the viewer.

**Acceptance:** each edit measured on synthetic audio; fade endpoints exact; normalise reaches the target peak within 0.01 dB; undo/redo returns bit-identical arrays; Save As decodes at the source rate/depth; overwrite undo restores the original SHA-256; dry run leaves bytes, tags and mtime unchanged; new-tool registration and contract locks pass.

**Tests and locks:** `waveform_editor/tests/test_*.py`; `audio_suite_shared/tests/test_waveform_edits.py` and `test_trace_selection.py`; frozen lists in `test_tool_plugin`, `test_app_state`, `test_runner`, `test_callback_payload_contract`, `test_completion_seam`, `test_suite_app_contract`, `test_guide_resolution`; `cli_schema.json`.

**Docs:** new Waveform Editor guide and images; Spectral Viewer, Master Driver, CLI reference; `CHANGELOG.md` Added.

**Risk:** the largest GUI surface in the plan. Land the pure edit and selection modules with tests first, then the tool shell, then Tk.

**Progress (2026-12-18):** stage 1 landed — `audio_suite_shared/trace_selection.py` and `audio_suite_shared/waveform_edits.py`, with `audio_suite_shared/tests/test_trace_selection.py` and `test_waveform_edits.py`; `TimeFreqSelection` delegates its time-bound checks and `SelectionError` to the shared module; `documentation/docs/api.md` lists both modules. Stage 2 landed the `waveform_editor` package (`core/edit_script.py`, `core/audio_io.py`, `core/file_processor.py`, `utils/cli_args.py`, `cli.py`, `app.py`), `Waveform_Editor.pyw`, the Master Driver card, registry/CLI/schema/state/argument wiring, the user guide and rebuilt guide `.docx`/deck, and the lock and `posix-smoke` updates; the CLI payload corpus and schema are recorded. Stage 3 landed the Tk editing window (`waveform_editor/app.py`, `ui/canvas.py`, `ui/controls.py`, `core/preview.py`): per-channel waveform canvas, drag selection with exact sample frames, typed start/end entries that keep the canvas shade in step, zoom/scroll and playhead, all edit actions and edit script, 50-step undo/redo, playback and A/B level match with a dedicated original snapshot, Dry run, Save As with open-source refusal, Save over original inside one undo batch and Undo save, and a two-file preview cache. The launcher opens the window with all arguments as hints shown in the status bar and Dry run plan; the manifest declares `standalone=True`. Spectral Viewer gained the time-range readout and Open in Waveform Editor, with readout reset and button disable on empty, failed or missing rescans. The Waveform Editor guide, Spectral Viewer guide, Master Driver guide, CLI reference, CHANGELOG, docs index and presentation are rebuilt. Gate 2026-12-18: compileall, ruff check, ruff format --check, mypy (654 source files), bandit 0 High/0 Medium (82 Low), bare pytest 15,552 passed, 2 skipped, 35 deselected, coverage 91.23%; changed-in budget recorded (3,963 note lines).

---

### WP-2 Spectral Repair upgrade — `3.6.0` (after WP-1), Portable core, L

**Current state (validated 3.5.1):** `spectral_repair/core/selection.py` has `TimeFreqSelection` with expand/contract/neighbours. `core/ops.py` has heal methods `interpolate` and `spectral`, `replace_from`, and a measured `RepairReport`. `core/undo.py` already keeps a 50-step in-memory edit stack (undo/redo), and saving records a byte-exact `record_audio_overwrite_snapshot` entry in `batch_undo`. There is no audio playback in Spectral Repair (the spectrogram edits are previewed visually; sound is not). So undo, visual preview and single-region heal already exist; the plan's old "non-destructive undo" item was already done.

**Change:**
- **Multiple regions:** the editor holds an ordered list of `TimeFreqSelection` regions (add, remove, select active). A repair applies to the active region or all selected regions; `RepairReport` names each region.
- **Harmonic repair:** **NEW** heal method `harmonic` in `core/ops.py`. It estimates the harmonic partials that continue through the selection from the frames immediately before and after it, rebuilds those partials across the selection, and fills the residual with the existing interpolation. Bins outside the selected time×frequency region are left unchanged.
- **Before/after preview loop:** play the selection before and after the pending repair, looped, using `audio_suite_shared/audio_playback.py` (new use of the shared playback module; nothing is written until Save).
- `TimeFreqSelection` time bounds delegate to WP-1's `TimeSelection`.
- Keep the current limits and degenerate-audio refusal. Remove nothing from the single-region workflow.

**Acceptance:** fixture of steady partials plus broadband noise inside the selection: harmonic repair moves the partial energy closer to the clean reference than interpolation does, and adds no energy outside the selected bins; non-selected bins and all audio outside the edited region are unchanged; two disjoint regions each produce a measured report; undo/redo and the byte-exact batch undo still pass; the preview plays the before and after audio and leaves bytes/tags/mtime unchanged.

**Tests and locks:** `spectral_repair/tests/test_selection.py`, `test_ops.py`, `test_undo.py`, `test_app.py`, `test_cli.py`; callback/report contracts where touched.

**Docs:** Spectral Repair guide, CLI reference if options change; `CHANGELOG.md` Changed.

**Risk:** harmonic tracking on real music is heuristic. If it does not beat interpolation on the synthetic fixture, record the measurement in the Decision Log and do not make it the default method.

---

### WP-3 Restoration multi-mode chain — `3.6.0`, Portable core, L

**Current state (validated 3.5.1):** `restoration/core/file_processor.py` has `MODES = ("declip", "decrackle", "wowflutter", "dereverb")`, one mode per run, per-mode metrics and undo snapshots. The shared `audio_suite_shared/inplace_workflow.py` already records a byte-level `record_audio_overwrite_snapshot` before the in-place write.

**Change:**
- **NEW** `restoration/core/chain.py`: ordered `Stage` list (mode plus that mode's existing settings), validation (no empty chain, each stage valid), per-stage measured `StageReport` and a total report that keeps the existing metrics. Persist named chains in `suite_config` under `restoration_chain_presets`. The single-mode entry stays and is treated as a one-stage chain; `MODES` is unchanged.
- **Auto-diagnosis:** pure `diagnose(audio)` that measures the indicators the modes already gate on (clipping, impulsive clicks, pitch drift, reverb decay), reusing each mode's measurement code, and returns recommended stages with the measured values. It never applies a stage without user confirmation.
- **GUI:** stage list with add/remove/up/down, per-stage settings, preset save/load/delete, dry run and the report. **CLI:** `--stages declip,decrackle` (ordered) and `--diagnose` (text or JSON, no writes); the existing single-mode flags/presets keep working. Options live in the tool's `utils/cli_args.py` and GUI model with a parity test; WP-12 will only add the cross-tool option rule.
- Writes go through the existing shared in-place workflow so the byte snapshot, temp-file swap and read-only-format skip are not re-implemented.

**Acceptance:** order matters (decrackle→declip and declip→decrackle give measurably different results on a fixture that has both clicks and clipped peaks); every stage is measured on real temp audio; dry run and `--diagnose` write nothing (bytes/mtime unchanged); a failing stage leaves the source unchanged; presets round-trip through `suite_config`; CLI and GUI option parity passes; existing single-mode tests unchanged.

**Tests and locks:** `restoration/tests/test_processor.py`, `test_cli_args.py`, `test_app.py`; new `test_chain.py`; option parity lock.

**Docs:** Restoration guide, CLI reference; `CHANGELOG.md` Added.

**Risk:** a long chain multiplies run time. Progress names the current stage ("stage 2 of 4"). Diagnosis thresholds are heuristics and the report shows the measured values beside the recommendation.

---

### WP-4 Converter controls — `3.6.0`, Portable core, M

**Current state (validated 3.5.1):** `music_format_converter` has `QUALITY_PRESETS`, `SAMPLE_RATE_PRESETS`, `BIT_DEPTH_PRESETS`; TPDF dither with the tri-state `--dither/--no-dither` switch (default on); fixed `RESAMPLER = "soxr"` in `core/ffmpeg_params.py`; `-map_metadata 0`; `-y` overwrite; stream copy only as an unknown-format fallback. `-map 0:a` excludes attached pictures, so embedded artwork does not reach the output. `core/file_processor.py` already records an audio overwrite snapshot when it replaces an input.

**Change:**
- **NEW** `music_format_converter/core/encoding_options.py` (one dataclass used by CLI, GUI and Master Driver): quality preset or explicit bitrate in kbps for lossy codecs; VBR/CBR where the encoder supports both (unsupported pairs refused with a named message); resampler choice `soxr|sox|swr` (default `soxr`, fed to FFmpeg `aresample=resampler=...`). Dither stays the existing TPDF on/off; no new dither method. Presets fill the fields and remain available.
- **Stream copy:** `--copy` (GUI checkbox) remuxes without re-encoding, only when the source codec is valid in the target container (`FORMAT_MATRIX` / `CODEC_TO_EXTENSION`). Incompatible pairs and any rate/depth/bitrate change with `--copy` are refused. The report says copy, not encode.
- **Artwork and tags:** map the embedded attached-picture stream to the output (drop other video and subtitle streams) so artwork survives alongside the existing `-map_metadata 0` tag copy.
- **Overwrite rules:** `--overwrite {replace,skip,rename}`; CLI default `replace` (today's behaviour), GUI default asks. `skip` leaves an existing output untouched; `rename` picks the next free `_1`, `_2` name; the report names the result.
- CLI and GUI both build `EncodingOptions`; extend the existing CLI-arg and option-parity tests.

**Acceptance:** decoded sample rate, depth, duration and measured bitrate for presets and explicit bitrate; VBR/CBR only where supported and refused elsewhere; each resampler selected in the filter chain; copy mode keeps the codec bitstream and reports copy, with no encoder run; embedded JPEG bytes, standard tags and custom tags equal before/after in MP3, M4A and FLAC; overwrite modes leave or create the expected files; no new dependency.

**Tests and locks:** `music_format_converter/tests/test_ffmpeg_params.py`, `test_cli_args.py`, `test_file_processor.py`, `test_cli.py`, `test_app.py`; utility card option parity.

**Docs:** Music Format Converter guide, CLI reference; `CHANGELOG.md` Added.

**Risk:** encoder capabilities depend on the FFmpeg build. Use one capability table in `encoding_options.py`, probe or refuse unsupported combinations, and test the table.

---

### WP-5 Denoise engine choice (gated) — `3.7.0`, Portable core, S + M

**Current state (validated 3.5.1):** `noise_reduction/core/rnnoise_engine.py` already resamples internally and returns source rate, channel count and identical length. The speech-training warning exists in docstrings and the GUI. RNNoise output is 16-bit (`NEURAL_OUTPUT_BITS = 16`), and a wider source is refused unless `allow_16bit_output=True`. `noise_reduction_params.neural_selected()` chooses spectral or neural. `audio_suite_shared/optional_deps.py` has only `DEMUCS` and `RNNOISE`. No music denoise package is named or installed. The 2026-12-17 survey found speech/vocals engines (for example DeepFilterNet3 ports and DPDFNet, Apache-2.0) but no confirmed open-source, music-preserving neural denoiser with float I/O and a compatible licence.

**Change — Stage A, engine spike (gated, 3 working days):**
- Evaluate at most one speech/vocals engine and, only if one exists, one music engine. Candidate speech engines to test: DeepFilterNet3 (ONNX or PyTorch port) and DPDFNet. Earlier survey sources do not confirm Windows Python 3.11 wheels, float output or licence compatibility, so all three must be verified.
- **Exit criteria for an engine:** installs with `pip` on Windows and Linux from PyPI (or a pinned release); licence compatible with the GPL-3.0 suite; accepts float audio and returns float; handles 44.1/48 kHz stereo; runs on CPU; can be stubbed in tests. Record the measured speed on a 3-minute stereo fixture.
- Passing engine(s) become the new optional engine(s). If no engine passes, record "none" in the Decision Log and take the fallback.

**Change — Stage B, delivered either way:**
- Keep the spectral gate as the default. Add an explicit engine choice `spectral|rnnoise|<new>`; no silent fallback. The report, CLI JSON and GUI name the engine and its measured reduction.
- RNNoise keeps its honest limits: the 16-bit model output and the existing wider-source refusal stay, and the warning stays. Do not claim 24-bit output from RNNoise; resampling was never its limitation.
- **If an engine passes:** add it to `optional_deps.py`, the `ml` extra and the installer/`doctor` probe; lazy import with a named missing-dependency refusal; write output at source rate, channels, length and, for float engines, source bit depth; measure noise reduction and signal preservation; add guide and tests.
- **Fallback (no engine passes):** WP-5 closes with the engine picker, explicit limits in report and guide, and no new dependency. Speech/music neural denoise inside Audio Refinery is deferred (section 3).

**Acceptance:** stubbed engine path proves rate, depth, channels, length and dry-run no-write; spectral gate behaviour unchanged; RNNoise wider-source refusal still tested; any installed-engine path runs only under the `real_ml` marker.

**Tests and locks:** `noise_reduction/tests/*`, `audio_suite_shared/tests/test_optional_deps.py`, Audio Refinery noise-stage tests and completion seam.

**Docs:** Audio Refinery guide (neural stage and engine limits), `CHANGELOG.md` Changed or Added as applicable.

**Risk:** gated; the spike must not block 3.7.0.

---

### WP-6 Stem Separator breadth — `3.7.0`, Portable core, M

**Current state (validated 3.5.1):** `stem_separator/core/models.py` has `MODEL_CHOICES = ("htdemucs", "htdemucs_ft")`, `STEM_NAMES = ("vocals", "drums", "bass", "other")`, `MODEL_SAMPLE_RATE = 44100` and `STEM_SUFFIX = ".wav"`. `core/demucs_engine.py::write_stem` converts float arrays to 16-bit PCM through pydub, so 24-bit and FLAC are not possible today. Device resolution and the GPU report (`gpu_utils.resolve_device`, `describe_device`), on-demand Demucs install, missing-dependency refusal and the folder batch with its duplicate-output guard already exist. `tests/test_models.py` currently asserts that `piano` is rejected. `soundfile` is already installed as a dependency of librosa (`dsp_dynamics.py` imports it); `librosa` is a required dependency.

**Change:**
- **Model registry:** add `htdemucs_6s` to `MODEL_CHOICES`; map each model to its stems (`htdemucs` and `htdemucs_ft`: four; `htdemucs_6s`: adds `guitar`, `piano`). `normalise_stems(stems, model=...)` validates against the selected model's stems. The default model and its four stems are unchanged.
- **Two-stem mode:** `--two-stem` exports `vocals` and `instrumental` (the float sum of every non-vocal stem). Measure the instrumental peak; if it exceeds 0 dBFS, scale it by the measured peak and report the gain so nothing clips.
- **Output options:** `--format {wav,flac}` and `--bit-depth {source,16,24}` and `--sample-rate {model,source}`; defaults stay model rate, 16-bit WAV, so existing runs and tests keep their output. Write with `soundfile` (16/24-bit PCM WAV, 16/24-bit FLAC, float when needed) and resample stems back to the input rate for `source`. Declare `soundfile` in `[project] dependencies` (already in the lock via librosa; no new wheel). `mix.wav` follows the chosen format, depth and rate.
- Keep the folder batch, duplicate-output guard, on-demand install and GPU report. There is no separate "batch queue": the Master Driver's `batch_orchestrator.py` already queues batch steps. CUDA PyTorch installation is a guide note (how to install a CUDA build and confirm it in the device report), not an installer change.

**Acceptance:** 6-stem stub run exports six stems or the selected subset, and `piano`/`guitar` are refused for 4-stem models; 24-bit FLAC and 24-bit WAV decode at the declared depth and measure the expected length and level; `source` rate output matches input rate; two-stem sums measure within tolerance and never clip; dry run writes nothing; an installed-Demucs fixture run is marked `real_ml` and skipped when Demucs is absent.

**Tests and locks:** `stem_separator/tests/test_models.py`, `test_demucs_engine.py`, `test_file_processor.py`, `test_cli_args.py`, `test_cli.py`, `test_app.py`; payload and completion contracts where touched.

**Docs:** Stem Separator guide, CLI reference (model list becomes three); `CHANGELOG.md` Added.

**Risk:** `htdemucs_6s` is slower and its extra stems are lower quality; the report names the model. First use of a model downloads weights (existing on-demand flow).

---

### WP-7 WMA/ASF tags and extended Tag Editor — `3.7.0`, Portable core, L

**Current state (validated 3.5.1):** `audio_suite_shared/audio_formats.py` already has `FORMAT_MATRIX[".wma"].writable = True`; only `tag_writable` is `False`. `.aac` is `tag_writable = False`. `TagHandlerFactory` refuses a `tag_writable = False` container already, and its `_HANDLER_FAMILIES` has six families with no ASF. `EDITABLE_FIELDS` has nine fields (`title, artist, album, album_artist, track, disc, year, genre, comment`), but Tag Editor's `FIELD_LABELS` has only eight (no `disc`). `MP4Handler` already supports all nine editable fields, artwork (`covr`) and plain lyrics (`©lyr`). Tag Editor already has validation, Templates, Copy Fields, CSV import/export and bulk operations. `tests/test_tag_helper.py` freezes `EDITABLE_FIELDS`; `asx_stub.py` schema v1 freezes nine fields; `tag_field_engine.CONVENTIONS` is `(id3, vorbis, mp4, apev2)`.

**Change:**
- **ASF/WMA handler:** **NEW** `audio_suite_shared/tag_helper_asf.py` (family `asf`, convention `asf`, key form = ASF attribute name), using mutagen's ASF support. Map the nine editable fields to standard ASF attributes (`Title`, `Author`, `WM/AlbumTitle`, `WM/AlbumArtist`, `WM/TrackNumber`, `WM/PartOfSet`, `WM/Year`, `WM/Genre`, `Description`), plus custom attributes, artwork (`WM/Picture`) where mutagen supports it, and the common key-rule fields used by Tag Field Updater. Register the family in `TagHandlerFactory` for `.wma` and set `FORMAT_MATRIX[".wma"].tag_writable = True` (do not change any other matrix flag). Raw `.aac` stays untaggable with its existing refusal.
- **One field table:** add the `asf` convention and its keys to `tag_field_engine.py` (editable and key rules) so Tag Editor, Tag Field Updater and the Scrubber treat WMA like the other families. Keep `EDITABLE_FIELDS` at nine fields and keep `asx_stub` schema v1 at nine fields.
- **Tag Editor fields:** keep the nine core fields; add a separate Tag Editor field list (backed by the handler API and `TagFieldEngine`) that shows `disc`, artwork (embed/replace/remove via `embed_artwork`/`extract_artwork`), plain lyrics and synced lyrics where the handler supports them (MP3, Vorbis, APEv2 have both; MP4 has plain only), multi-value editing where the container supports it (ID3v2.4 null-separated text, Vorbis/APEv2 lists, MP4 multiple data atoms) and custom/freeform fields. Add **NEW** `write_custom_field(name, value)` to the handler interface (the read side exists) and implement it for every convention. CSV import/export and Copy Fields include the new fields; bulk operations and validation stay.
- "Support M4A fully" from the old plan is removed: the existing MP4 handler already covers the nine editable fields, artwork and plain lyrics; nothing is added for M4A beyond the shared custom-field and multi-value work.

**Acceptance:** a real WMA file (made with FFmpeg `wmav2`) round-trips all nine fields and a custom attribute, and its decoded audio PCM is unchanged; `.wma` tag writes now succeed and `.aac` still refuses with the standard message; matrix and factory parity tests pass; Tag Editor round-trips fields, custom fields, multi-value, lyrics and artwork per container (MP3, FLAC, OGG, Opus, M4A, WMA, APEv2) with a real-file FLAC in-place mutation test and audio bytes otherwise unchanged; CSV export/import covers the extended fields.

**Tests and locks:** `audio_suite_shared/tests/test_tag_helper*.py`, `test_tag_handler_factory.py`, `test_tag_field_engine.py`, `audio_suite_shared/tests/test_audio_formats.py` / `tests/test_audio_formats.py`; `tag_editor/tests/*`; `tag_field_updater/tests/*`; `tests/test_tag_helper.py` (frozen tuple unchanged).

**Docs:** Tag Editor, Tag Field Updater, Metadata Scrubber, Music Format Converter, format-matrix pages, CLI reference; `CHANGELOG.md` Added/Changed.

**Risk:** mutagen's ASF writer rewrites the ASF object layout. Every WMA test decodes the audio and compares PCM, and uses a real WMA file, not a stub.

---

### WP-8 Discogs/MusicBrainz lookup and Tag Field Updater rules — `3.8.0`, Portable core, L

**Current state (validated 3.5.1):** `tag_field_updater` already has multi-line filename patterns, `TransformationRules`, and named action groups (lists of filename patterns) saved in shared config under `tag_field_updater_action_groups` via `utils/config.py`. A MusicBrainz client exists in `audio_fingerprinter` for AcoustID enrichment and ISRC lookup by ID; it does not do text search. No Discogs provider exists. `audio_suite_shared/security/key_manager.py::KeyManager` is the existing key store.

**Change:**
- **Shared provider layer:** **NEW** `audio_suite_shared/metadata_providers.py` with two search providers. **Discogs:** `https://api.discogs.com/database/search` and release fetch, token loaded through `KeyManager`, a User-Agent header, one page of candidates. **MusicBrainz text search:** WS/2 `release` query in JSON with the required User-Agent and at most one request per second; share the HTTP session and rate limiter with the Fingerprinter's MusicBrainz client rather than adding a second one. Both return normalised candidates (provider, provider ID, score, artist, title, album, year, track count, formats) and a match confidence from normalised artist/title/year agreement (same punctuation-curly-quote normalisation as the AcoustID tie-break in `AGENTS.md`). Offline, HTTP 429/5xx, bad token and no-result outcomes are named results, never crashes.
- **Tag Editor Lookup:** a Lookup panel in the Tag Editor window and a `--lookup` mode on the existing `tag-edit` CLI command. Fields prefilled from the selected file's tags; search one provider or both; candidate table shows current value versus proposed value per field, confidence and source; the user ticks fields to apply. Applying writes through the handlers inside the undo batch (dry run writes nothing; token and headers never appear in logs or reports).
- **Tag Field Updater terms (defined here to remove the old ambiguity):** a **saved template (action group)** is a named list of filename patterns, which already exists. **NEW condition:** a predicate attached to a field rule — `field is empty`, `field is not empty`, `field equals/contains/regex`, or `filename matches pattern` — that decides whether the rule runs. **NEW rule template:** a named ordered list of conditional rules (set, replace, prefix, suffix, case, slash rule) saved in shared config next to the action groups. Existing action groups keep their format and behaviour. GUI editor plus CLI `--template <name>`, `--preview`, save/list/delete; preview table shows file, field, before, after and the rule that fired; dry run writes nothing. Extend the existing tag-field-updater pattern parity lock.

**Acceptance:** mocked-HTTP tests for both providers, pagination-limited to one page, rate limiter, failure outcomes, and no secret in logs/reports; candidate application round-trips through tag handlers and undo restores the original tags; dry run writes nothing; template/condition round-trip; preview matches the applied result file by file; existing action groups and their tests unchanged.

**Tests and locks:** new `audio_suite_shared/tests/test_metadata_providers.py`; `tag_editor/tests/*`; `tag_field_updater/tests/*`; `tests/test_tag_field_updater_patterns_parity.py`; callback and report contracts where touched.

**Docs:** Tag Editor, Tag Field Updater, Audio Fingerprinter, CLI reference; `CHANGELOG.md` Added.

**Risk:** live services change and rate-limit. Tests use saved fixtures; a live check is optional and recorded in the Decision Log. Discogs needs a user account and token; MusicBrainz search works without one. **Checked 2026-12-18:** MusicBrainz WS/2 search answered HTTP 200 from this machine without authentication; the Discogs API answered HTTP 401 (`You must authenticate to access this resource.`) and no Discogs token is stored in the suite config or the environment, so a live Discogs check needs a token first.

---

### WP-9 CD Ripper archival — `3.8.0` (after WP-8), **WINDOWS-ONLY**, L

**Current state (validated 3.5.1):** `cd_ripper/core/ripper.py` has AccurateRip (`accuraterip.py`), `RipVerificationMode` (`off`, `twice`, `accuraterip`), C2 diagnostics, read-offset detection, CUE write and `rip_log.py`. `drive_handler.py` uses IOCTL TOC plus SCSI READ CD (`0xBE`) with absolute LBAs. `track_processor.py` rejects chunks whose repeated reads never agree (default `max_read_attempts = 3`). There is no pregap/index-00 handling, HTOA, CD-TEXT, CTDB, selectable read mode or test-and-copy. Platform branches already fail fast on non-Windows.

**Change:**
- **TOC and CD-TEXT:** extend `drive_handler.py` to issue READ TOC with format `0x02` (full/raw TOC, for index-00/pregap descriptors) and format `0x05` (CD-TEXT packs). Parse R-W CD-TEXT packs into album title/artist and per-track title/artist. CD-TEXT becomes metadata used before a network lookup, never overriding user edits.
- **HTOA and pregap:** add a relative-address READ CD (`0xBE`) path to read the two-second pregap before track 1. Detect non-silent HTOA, write it as a separate `HTOA.wav` in the output folder and record its length in the log; extend `audio_suite_shared/cue_generator.py` (`CueFileSpec`, `TrackSpec`) to emit `PREGAP`/`INDEX 00` without changing existing callers. A silent pregap is reported as "none"; a drive that refuses the read reports "HTOA unreadable" and continues the rip.
- **CTDB verification:** **NEW** `cd_ripper/core/ctdb.py`. Build the CTDB TOC string (colon-separated track start frames and lead-out relative to track 1), request `https://db.cue.tools/lookup2.php?version=3&ctdb=1&fuzzy=1&toc=<toc>`, and parse `<entry confidence="..." trackcrcs="..." crc32="...">` XML. Verification only: **no submission to CTDB**. Compare local per-track CRCs/CTDBID using the existing offset window. Outcomes per track: match (with confidence), mismatch, not found, offline. Network and HTTP errors are non-fatal, like AccurateRip. `requests` is already a required dependency.
- **Read modes:** `--read-mode {burst,secure,paranoid}` (GUI setting too): `burst` = one read per chunk; `secure` = the current verified read (two agreeing reads, re-read to `max_read_attempts = 3`); `paranoid` = at least `--read-attempts` (default 4, minimum 3) agreeing reads plus the C2 check. The existing `RipVerificationMode` post-read checks stay unchanged.
- **Test-and-copy:** `--test-and-copy` rips every track to temporary PCM once, runs the verification checks (rip-twice, AccurateRip, CTDB) on that PCM, and encodes outputs only from verified PCM. A mismatched track is reported and not encoded. Dry run does no device read.
- **Logs:** extend `rip_log.py` with an EAC-style record: drive, TOC, HTOA/gap presence, CD-TEXT summary, read mode, per-track retries and C2/SCSI errors, AccurateRip and CTDB results, and verification outcomes.
- **Metadata:** add Discogs candidate search to the Metadata step through WP-8's provider (barcode/catalogue number, or artist and title); candidates are shown and never auto-selected. MusicBrainz disc matching stays.
- **Platform:** all of this stays Windows-only; non-Windows exits with the named requirement, as today.

**Acceptance:** parser fixture tests for raw TOC, index-00, CD-TEXT packs, CTDB XML, CTDB "not found" and an offline/error response; CDB-builder tests for format `0x02`, format `0x05` and relative-address READ CD; mocked SCSI tests for each read mode and its retry counts; HTOA and CUE output measured from fixture PCM; test-and-copy encodes only after a passing verification; manual real-drive check recorded in the Decision Log (date, Windows build, drive, disc). **Checked 2026-12-18:** the dev host (Windows 11 Home, build 26200) has a real optical drive at `E:` (HL-DT-ST DVD+/-RW GU90N, DVD writer) with no disc loaded, so the real-drive check is possible when an audio CD is inserted. If no drive or disc is available, the release note says the optical path was verified with fixtures and mocks only — completion of the code does not wait on hardware or the network.

**Tests and locks:** `cd_ripper/tests/test_ripper_core.py`, `test_drive_handler.py`, `test_accuraterip.py`, new parser/CTDB tests, `test_cli_args.py`, platform guard tests; guide and CLI reference.

**Docs:** CD Ripper guide, platform matrix (still Windows-only, unchanged), CLI reference; `CHANGELOG.md` Added.

**Risk:** the only WP that needs optical hardware and a live network for a final manual check. Those checks are recorded separately and never block the gate.

---

### WP-10 Key, BPM, mood and DJ export — `3.9.0`, Portable core, L

**Current state (validated 3.5.1):**
- **Key:** `key_engine.analyze_key` returns `KeyAnalysis` with key and confidence; `key_detector/core/file_processor.py` calls `detect_key` and writes only `KEY`. No Camelot value is written. The Camelot mapping `camelot_for_key` lives in `library_stats/core/playlist_export.py` (tests in `library_stats/tests/test_playlist_export.py`).
- **BPM:** `bpm_analyzer/core/bpm_detector.py` computes onset periodicity in `_measure_window` and uses it as the refusal gate; `detect_bpm` returns an int. The CLI JSON already has `skipped_files` records with `filename`, `reason` and `onset_periodicity`. Success results carry no periodicity or confidence.
- **Mood:** `mood_analyzer/core/signal_mood_engine.py` is a deterministic Russell circumplex heuristic; `MoodAnalysis` has valence, arousal, mood words, confidence and energy. `mood_analyzer/core/file_processor.py` already writes mood tags plus `write_mood_confidence` and `write_energy` (`MOOD_CONFIDENCE`, `ENERGYLEVEL`). `tests/data` has `bpm_corpus` and `key_corpus` only; there is no mood corpus.
- **Exports:** Library Stats exports CSV, JSON, M3U, HTML and a Camelot column; there is no Rekordbox XML export.

**Change:**
- **Shared key notation:** move `camelot_for_key` and its tables to **NEW** `audio_suite_shared/music_keys.py`; Library Stats imports it and its local copy is deleted (the table test moves with it). Key Detector imports the same mapping.
- **Key Detector:** when the key passes the existing gate and the run is not dry, write `CAMELOT` and `KEY_CONFIDENCE` (two decimals) as custom fields beside `KEY`, using the `write_custom_field` path from WP-7; report confidence and Camelot per file; add `camelot` and `key_confidence` to the CLI JSON. `Unknown` writes nothing, as today.
- **BPM Analyzer:** add **NEW** `detect_bpm_with_evidence(...)` returning the BPM, onset periodicity and the winning window; `detect_bpm` keeps returning an int and delegates. Write `BPM_CONFIDENCE` (periodicity to two decimals) when the BPM is tagged and the run is not dry; report and JSON add `onset_periodicity` for successes. Keep `skipped_files` exactly as it is (refusal detail already exists). Add success-floor assertions on `tests/data/bpm_corpus`.
- **Mood Analyzer:** no recalibration and no new corpus. Make the model explicit: report and JSON carry `"model": "russell-circumplex-heuristic-v1"` and the already-computed confidence; add confidence to the report/JSON if either omits it. The guide states it is a heuristic signal model, not a trained valence-arousal model. Tags and thresholds stay unchanged.
- **Rekordbox XML export:** in Library Stats, add a Rekordbox XML export (`--export rekordbox` with an export path, and a GUI option) written by **NEW** `library_stats/core/rekordbox_export.py`: `DJ_PLAYLISTS` version 1.0.0, `COLLECTION`/`TRACK` entries (sequential `TrackID`, `Name`, `Artist`, `Album`, `Genre`, `TotalTime` in seconds, `AverageBpm`, `Tonality` = Camelot when available else key, `Location` = `file://localhost/` plus URL-quoted absolute path with forward slashes) and a `PLAYLISTS` tree. XML-escape every text value. Engine DJ needs no separate writer: Engine DJ 5.x's Import Assistant reads a Rekordbox XML file (Preferences > Library > Rekordbox Library, then Import > Rekordbox). Existing M3U, CSV, HTML and JSON exports are unchanged.

**Acceptance:** Camelot table tests run from shared code and Library Stats; custom-field round-trips per container for `CAMELOT`, `KEY_CONFIDENCE` and `BPM_CONFIDENCE`; CLI JSON schema fixtures updated and validated; BPM corpus success floor passes; Rekordbox XML parses back with the same track order, fields, escaped characters and URL-encoded paths; export parity locks pass. One manual import of the generated XML into a real Rekordbox or Engine DJ installation is recorded in the Decision Log. **Checked 2026-12-18:** neither Rekordbox nor Engine DJ is installed on the dev host (no install folder, uninstall entry, running process or shortcut found), so that manual check needs one of those apps installed first; if no app is available, the release note says the XML was validated by tests only.

**Tests and locks:** `key_detector/tests/*`, `bpm_analyzer/tests/*`, `mood_analyzer/tests/*`, `library_stats/tests/test_playlist_export.py`, `test_cli.py`, `test_app.py`, `audio_suite_shared/tests/test_music_keys.py`, `tests/data/cli_payloads.json`, `cli_schema.json`, `test_library_stats_export_parity.py`, `test_utility_card_option_parity.py`.

**Docs:** Key Detector, BPM Analyzer, Mood Analyzer, Library Statistics, CLI reference; `CHANGELOG.md` Added/Changed.

**Risk:** new custom tags add bytes to files; round-trip tests cover every container. The XML structure is stable and covered by tests; app import depends on the installed version.

---

### WP-11 Loudness and R128 — `3.9.0`, Portable core, M

**Current state (validated 3.5.1):** ReplayGain writes only `REPLAYGAIN_TRACK_GAIN`, `REPLAYGAIN_ALBUM_GAIN`, `REPLAYGAIN_TRACK_PEAK`, `REPLAYGAIN_ALBUM_PEAK` through `audio_suite_shared.tag_helper_writer.write_replaygain`; Opus files therefore get `REPLAYGAIN_*` comments that RFC 7845 says they SHOULD NOT have. No R128 tags are written or read (`VorbisHandler.read_replaygain` reads only `replaygain_*`). `tests/test_loudness_agreement.py` compares probe, normalizer (`loudnorm`) and ReplayGain within 0.1 dB. Library Stats QC uses `audio_suite_shared.audio_probe` (`measure_forensics`, `measure_loudness`), and ReplayGain's `ffmpeg_metrics.py` already calls the shared probe. **The real gap:** `audio_refinery/core/measure.py::measure_loudness_metrics` (line 338) still runs its own FFmpeg `loudnorm` command and JSON parse. `audio_suite_shared/lossless_gain.py` handles MP3 lossless gain and is unchanged.

**Change:**
- **Opus R128 tags:** when the file extension is `.opus`, write `R128_TRACK_GAIN` and `R128_ALBUM_GAIN` as ASCII Q7.8 integers: `round((gain_dB - 5.0) * 256)` where `gain_dB` is the ReplayGain gain at the -18 LUFS reference (R128 is relative to -23 LUFS), clamped to the int16 range. Remove `REPLAYGAIN_TRACK_GAIN` and `REPLAYGAIN_ALBUM_GAIN` from the Opus comment header; keep `REPLAYGAIN_TRACK_PEAK` and `REPLAYGAIN_ALBUM_PEAK` because R128 has no peak tags; leave the OpusHead output gain untouched. All other formats keep writing the four `REPLAYGAIN_*` fields. There are no R128 LRA or true-peak tags; do not invent them.
- **Read back:** `read_replaygain` for Opus reads `R128_TRACK_GAIN`/`R128_ALBUM_GAIN` and converts to the -18 dB ReplayGain equivalent (`value / 256 + 5.0` dB), falling back to `REPLAYGAIN_*` for old files. Library Stats completeness and the Tag Editor therefore show a gain for Opus again.
- **Tag mode switch:** ReplayGain Analyzer gets `--tag-mode {auto,replaygain,r128}` and a GUI choice; `auto` (default) writes R128 for Opus and ReplayGain elsewhere, `replaygain` keeps the old Opus writing for compatibility, `r128` is refused for non-Opus files with a named message.
- **One loudness measurement:** replace `measure_loudness_metrics`'s private FFmpeg call with `audio_suite_shared.audio_probe.measure_loudness` (its `loudnorm` mode, or `ebur128` where the caller only needs measurement) and map the result to the existing dict keys so callers do not change; add any missing `LoudnessMetrics` field (`input_thresh`) with a test. Extend `tests/test_loudness_agreement.py` to compare ReplayGain, Audio Refinery and Library Stats QC on the same fixtures (0.1 dB for LUFS/LRA, 0.1 dB for true peak).
- Keep the MP3 lossless-gain path unchanged.

**Acceptance:** real Opus encode→tag→read round trip (encode with FFmpeg `libopus`): integer R128 tags match the formula, old ReplayGain gain tags are gone, peaks remain; a file with REPLAYGAIN gains only still reads via fallback; a non-zero OpusHead gain is handled correctly and pinned by test; FLAC, MP3 and M4A writing is unchanged; Audio Refinery adapter tests pass against the shared probe; the agreement test passes across all three tools.

**Tests and locks:** `replaygain_analyzer/tests/test_tag_writer.py`, `replaygain_analyzer/tests/test_ffmpeg_metrics.py`, `replaygain_analyzer/tests/test_file_processor.py`; `audio_suite_shared/tests/test_tag_helper.py`, `tag_helper_vorbis` tests; `audio_refinery/tests/test_measure.py`; `tests/test_loudness_agreement.py`; CLI option parity.

**Docs:** ReplayGain Analyzer, Audio Refinery, Library Statistics, CLI reference; `CHANGELOG.md` Added/Changed.

**Risk:** Opus gain is relative to the header gain, which FFmpeg applies on decode; the conversion test pins the sign and the 5 dB offset.

---

### WP-12 CLI parity and undo safety (watcher gated) — `4.0.0`, Portable core, M + gated L

**Current state (validated 3.5.1):**
- **Parity:** each tool has its own `utils/cli_args.py`, GUI and `master_driver/runner/arg_builder.py`; five parity locks exist (`test_utility_card_option_parity.py`, `test_driver_handshake_contract.py`, `test_tag_field_updater_patterns_parity.py`, `test_duplicate_threshold_parity.py`, `test_library_stats_export_parity.py`). The confirmed hidden GUI coupling: `metadata_scrubber/cli.py` always loads `metadata_scrubber_kept_tags` through `tag_prefs.load_kept_tags()` and has no flag to state kept tags.
- **Undo:** quarantine moves record a reorg snapshot. Duplicate Finder `delete` (`duplicate_finder/core/file_processor.py:747`) and `asx-stub` (`:771`) call `move_to_trash` with **no** undo snapshot. ASX extractor `remove_asx_file` (`asx_extractor/core/file_ops.py:144`) sends the `.asx` to the trash with **no** snapshot. Audio Normalizer (`audio_normalizer/core/normalizer.py:332`) records only `record_tag_edit_snapshot` before its re-encode, so undo restores tags of processed audio, not the audio bytes. `batch_undo.record_file_delete_snapshot` and its revert already exist; `record_audio_overwrite_snapshot` exists and is best-effort (no-op without an active batch, swallows failures).
- **Queue and watch:** the Master Driver already has a batch queue (`master_driver/batch_orchestrator.py`) with per-folder locking; no watch folder exists. Every tool CLI takes a folder, not individual files.

**Change — Part A, explicit CLI for saved preferences (do first):**
- Add `--keep-tags` (comma-separated custom tags; empty means keep none) to `audiosuite scrub`; it overrides `metadata_scrubber_kept_tags` for that run only. Without the flag the saved set is used as today.
- Add an AST lock test that fails when a CLI module reads a saved GUI preference without a corresponding explicit option, and fix each case it finds with an explicit flag. Do not attempt a single shared option layer across all tools in this WP.
- Keep the five existing parity locks.

**Change — Part B, undo safety:**
- **Duplicate Finder:** before `move_to_trash` for `delete` and `asx-stub`, read the file bytes and record `record_file_delete_snapshot`; for `asx-stub` also record the stub as a reorg `"copy"` so undo removes the stub; then move the duplicate to the Recycle Bin. On undo the original audio returns at its path and the stub is removed.
- **ASX extractor:** record a delete snapshot before `remove_asx_file` trashes or unlinks the `.asx`, so undo restores it.
- **Audio Normalizer:** record `record_audio_overwrite_snapshot(file_path, "write_normalise")` before the rewrite (as spectral repair and the shared in-place workflow do), replacing the tag-only snapshot on that path. Keep the album-gain tag snapshot.
- **Snapshot-or-refuse:** add strict **NEW** helpers in `batch_undo.py` (for example `require_active_batch()` and snapshot calls that report success and do not swallow failure). Destructive actions (duplicate delete/ASX stub, ASX source removal) and in-place rewrites must check that a batch is active and the snapshot is recorded before changing the file; if not, they leave the file untouched and report the action refused with the reason. Existing best-effort helpers stay for non-destructive tag writers that depend on their current behaviour.
- Tests use real temp files and `revert_batch_by_id`: file bytes and SHA-256 equal the pre-run file; stub removed on undo; refusal when no batch is active; snapshot failure leaves the file intact.

**Change — Part C, watch folder (gated, separate commit):**
- Run a 3-day design spike first and record its answer in the Decision Log: which chain runs (Master Driver batch or one tool); how a settled file is dispatched per file without rescanning the folder; where the processed-file ledger lives (shared `suite_config` key); how overlapping runs are prevented (`audio_suite_shared/run_lock`).
- If the spike proves safe per-file dispatch without changing every tool's file discovery, implement `audiosuite watch` (folder argument, size and mtime unchanged over two polls, debounce, dry run, stop) and a Master Driver watch control that calls the same loop. Tests with a temp folder: one settled file gives one run; a growing file is not dispatched until stable; dry run writes nothing; stop ends the loop.
- If it does not, close WP-12 without the watcher: record the spike result and add the watcher to section 3 as deferred. Do not ship a watcher that reruns the whole folder for each new file.

**Acceptance:** Parts A and B pass their tests and the existing parity locks; Part C is either implemented with its temp-folder tests or recorded as deferred with the spike result. Platform limits (Windows-first GUI, CLI-only `posix-smoke`, Windows-only CD Ripper) are stated in README and the platform matrix.

**Tests and locks:** `duplicate_finder/tests/*`, `asx_extractor/tests/*`, `audio_normalizer/tests/*`, `metadata_scrubber/tests/test_cli.py`, `audio_suite_shared/tests/test_batch_undo.py`, new CLI preference lock, `master_driver/tests/test_batch_orchestrator.py`, `tests/test_ci_posix_leg.py`.

**Docs:** Master Driver, Undo Tag Edits, Duplicate Finder, ASX Playlist Extractor, Audio Normalizer, Metadata Scrubber, CLI reference, README/platform matrix platform limits; `CHANGELOG.md` Added/Changed.

**Risk:** Part C is architecture-level and gated; Parts A and B are concrete, already-located fixes.

---

### Closeout each release

Run the full gate, regenerate guides, indexes and the platform matrix, check the spelling and changelog locks, update the README tool count if a tool was added, cut the release with `utilities/release.py`, and record the verification outcome (date, gate result, guide build, any manual check) in this plan. Any item deferred needs a dated Decision Log entry and a reason.

---

## 5. Decision Log

| ID | Date | Decision | Reasoning and evidence |
|---|---|---|---|
| D1 | 2026-12-17 | **Validation baseline is 3.5.1, and drift is checked at WP start.** Scope claim "all 12 weakness areas and 8 roadmap points" is removed; section 2 maps each area to a WP or a deferred item. | Every existing file and symbol below was read in the tree on this date. An unverified claim was the root cause of several stale plan lines. |
| D2 | 2026-12-17 | **WP-1 delivers a new shared time-selection model; WP-2 keeps `TimeFreqSelection` and adds multiple regions and harmonic repair only.** | `spectral_repair/core/selection.py` is the only selection model; `spectral_viewer` has none. WP-2's "non-destructive undo" is already done: `spectral_repair/core/undo.py` has a 50-step edit stack and `record_audio_overwrite_snapshot` on save. Freehand/lasso, transient tools and batch presets are deferred. |
| D3 | 2026-12-17 | **WP-3 adds chain, presets and diagnosis; new restoration modules are deferred.** | `restoration/core/file_processor.py` already has `MODES` with four single modes, metrics and shared in-place byte snapshots. New modules are research work outside priority 3. |
| D4 | 2026-12-17 | **WP-4 adds resampler choice, not "dither choice".** Defer downmix, APE/MPC/DSF output and video audio extraction. | TPDF dither has a tri-state `--dither/--no-dither` (default on) and `RESAMPLER = "soxr"` is fixed; `-map 0:a` drops attached pictures; `FORMAT_MATRIX` marks APE/MPC/DSF `writable=False`. |
| D5 | 2026-12-17 | **WP-5 is gated by a 3-day engine spike with a stated fallback.** RNNoise's 16-bit limit is a model limit and stays. | `rnnoise_engine.py` already resamples and preserves rate/channels/length, and refuses wider sources unless `allow_16bit_output=True`. No music-preserving neural engine with float I/O was confirmed. `optional_deps.py` has only DEMUCS and RNNOISE. |
| D6 | 2026-12-17 | **WP-6 scope is `htdemucs_6s`, two-stem mode, output format/rate/depth and `soundfile`.** Drop "batch queue"; CUDA install is a guide note. | Device/GPU report, on-demand Demucs install, missing-model refusal and the folder batch already exist; `batch_orchestrator.py` already queues runs. `write_stem` is 16-bit pydub WAV. `soundfile` is already installed via librosa. |
| D7 | 2026-12-17 | **WP-7 changes only `.wma` `tag_writable` (not `writable`).** Keep `EDITABLE_FIELDS` and `asx_stub` schema v1 at nine fields; Tag Editor grows through a separate field list. Remove "Support M4A fully". | `.wma` `writable` is already `True`; `.aac` stays `tag_writable=False`; `MP4Handler` already supports nine fields, artwork and plain lyrics; `tests/test_tag_helper.py` and `asx_stub.py` freeze the nine fields; handler artwork and lyric methods already exist for most families. |
| D8 | 2026-12-17 | **WP-8 defines "template" as the existing saved filename-pattern action group and adds "condition" and rule templates as new terms.** Discogs searches via `KeyManager`; CD Ripper consumes the provider in WP-9. | `tag_field_updater` already has multi-line patterns, `TransformationRules` and shared `tag_field_updater_action_groups`; the old plan used "templates and conditions" without defining either. The MusicBrainz client in `audio_fingerprinter` is ID-based only; no Discogs provider exists. |
| D9 | 2026-12-17 | **WP-9 uses READ TOC format `0x02` (full TOC), format `0x05` (CD-TEXT), relative-address READ CD for HTOA, and CTDB verify-only against `https://db.cue.tools/lookup2.php?version=3&ctdb=1&fuzzy=1&toc=<toc>`.** Manual real-drive and live CTDB checks are recorded separately and never block completion. | MMC-3/4/5 define format `0x05` as CD-TEXT and format `0x02` as full TOC; the CTDB XML fields `confidence`, `trackcrcs` and `crc32` are published by CUETools clients and db.cue.tools. `track_processor.py` already has verified chunk reads and `max_read_attempts`. |
| D10 | 2026-12-17 | **WP-10 writes Rekordbox XML only; Engine DJ uses its Import Assistant to read that XML.** BPM work adds success confidence only. Mood is labelled a heuristic and is not recalibrated; no mood corpus is added. Defer beat grid, cue points, trained models and fake-lossless scan. | `bpm_analyzer` CLI JSON already carries `skipped_files` with `onset_periodicity`; `mood_analyzer` already writes `MOOD_CONFIDENCE` and `ENERGYLEVEL`; `tests/data` has no mood corpus; Engine DJ 5.x imports Rekordbox XML through its Import Assistant; `camelot_for_key` exists only in `library_stats/core/playlist_export.py`. |
| D11 | 2026-12-17 | **WP-11 adds R128 gain tags for Opus only (Q7.8, -23 LUFS reference), removes Opus `REPLAYGAIN_*` gains, keeps peaks, and reads both back.** The real measurement gap is `audio_refinery/core/measure.py::measure_loudness_metrics`. Standalone loudness report is deferred. | RFC 7845 section 5.2.1 defines `R128_TRACK_GAIN` and `R128_ALBUM_GAIN` and no peak or LRA tags; `write_replaygain` currently writes `REPLAYGAIN_*` to Opus; QC and ReplayGain already use `audio_probe`, while Audio Refinery still runs its own `loudnorm` command. |
| D12 | 2026-12-17 | **WP-12 Parts A and B are fixed in scope; the watcher (Part C) is gated by a 3-day spike with deferral as the fallback.** "Queued runs" is removed (the Master Driver batch queue exists); JSON-lines streaming and resumable jobs are deferred. | `metadata_scrubber/cli.py` reads `metadata_scrubber_kept_tags` with no flag; duplicate delete/asx-stub and ASX `remove_asx_file` have no snapshot; Audio Normalizer's snapshot is tag-only; CLI commands take folders, not files. |
| D13 | 2026-12-17 | **Frozen lists are changed only where the WP says so.** New Tag Editor fields do not change `EDITABLE_FIELDS`, `asx_stub` schema v1 or the Tag Field Updater field set. | `test_tag_helper.py`, `asx_stub.py` and the Tag Field Updater tests freeze those contracts; changing them would ripple through unrelated tools. |
| D14 | 2026-12-17 | **No WP adds a new required dependency.** WP-5's engine, if any, goes behind `ml` and the on-demand installer; WP-6 declares `soundfile`, already in the lock via librosa. | `pyproject.toml` lists librosa as required and `optional_deps.py` has only DEMUCS and RNNOISE. |
| D15 | 2026-12-18 | **Manual-check availability on the dev host: a real optical drive is present, Rekordbox/Engine DJ are not installed, MusicBrainz is reachable live, and Discogs is reachable but needs a token.** The WP-8, WP-9 and WP-10 manual checks stay optional and never block code completion. | Checked on Windows 11 Home (build 26200). `Win32_CDROMDrive` reports `E:` HL-DT-ST DVD+/-RW GU90N (DVD writer) with `MediaLoaded=False`; no Rekordbox or Engine DJ install folder, uninstall entry, running process or shortcut was found; MusicBrainz `GET /ws/2/release/?query=test&fmt=json` returned HTTP 200 without authentication; Discogs `GET /releases/249504` and `/database/search` returned HTTP 401 with `You must authenticate to access this resource.`, and neither `audio_suite_config.json` nor the environment holds a Discogs token. |
| D16 | 2026-12-18 | **WP-1 stage 1 lands the shared engine: `trace_selection.py` and `waveform_edits.py` with tests, and `TimeFreqSelection` delegates its time-bound checks and `SelectionError` to the shared module.** Stage 2 (tool package, GUI, Spectral Viewer, guide, schema, locks) follows. | Selections are half-open integer frame spans; `TimeSelection.clamp` refuses reversed or empty ranges, `expand` stops at the audio's edges and `contract` refuses to leave no frame. Buffers are float64 `(channels, samples)`; operations are pure, return `EditResult` (new buffer + `EditReport` with duration, sample count, channels, peak and RMS dBFS, `-inf` for silence), refuse non-finite or empty buffers, a whole-buffer delete, normalise of silence, a subnormal normalise peak and gain outputs that would overflow; fades use exact endpoints with a quarter-sine equal-power curve; `EditHistory` copies on push, mirrors the Spectral Repair 50-step stack and tracks a dropped base so `is_modified` stays true after trimming. `TimeFreqSelection` keeps accepting a negative start because its mask already treats it as covering from 0 (`test_ops.py` callers rely on it) and now refuses non-finite seconds. Tested on synthetic audio: crop/delete/paste samples, fade endpoints and midpoints, measured RMS/peak for gain and normalise, input immutability, bit-identical undo/redo and the 50-step bound. Gate 2026-12-18: compileall, ruff check, ruff format --check, mypy (640 files), bandit 0 High/0 Medium, bare pytest 15,240 passed, 2 skipped, coverage 91.03%; targeted docs build and locks 86 passed. No user guide change: the stage is internal, with no tool or option yet; the Waveform Editor guide lands with the tool. |
| D17 | 2026-12-18 | **WP-1 stage 2 lands the headless Waveform Editor: `waveform_editor` package, `audiosuite waveform` CLI, Master Driver card, launcher, guide, schema, docs, contract locks and `posix-smoke` selection; Tk GUI, Save As/overwrite UI and Spectral Viewer integration remain for the next stage.** The manifest ships `standalone=False` until the Tk window lands, so the driver requires a directory and runs the tool as a normal batch step (including Parallel mode). | `waveform_editor/{core/edit_script,core/audio_io,core/file_processor,utils/cli_args,cli,app}.py` and tests; `Waveform_Editor.pyw`; `master_driver/ui/cards/waveform_editor_card.py`; manifest, CLI app/schema, guide registry, state, argument builder and batch orchestrator entries; payload corpus and `cli_schema.json` recorded. File processor owns `options_error` (re-exported by `cli_args`), shared `process_edit_files`/`run_edit_batch`, and `audio_suite_shared.waveform_edits.measure_buffer`; a live in-place CLI test proves one real undo batch restores original bytes. Copies replace an existing `<stem>_edited` output and copies/in-place results drop tags; the guide states both, along with the copy-mode fix for non-WAV in-place errors. README, docs index, platform matrix, presentation, guide and CLI reference `.docx` rebuilt; `posix-smoke` adds five modules (130 tests, floor 1870). Gate 2026-12-18: compileall, ruff check, ruff format --check, mypy (650 files), bandit 0 High/0 Medium (82 Low), bare pytest 15,390 passed, 2 skipped, coverage 91.09%; changed-in budget recorded. |
| D18 | 2026-12-18 | **WP-1 completes with the Tk Waveform Editor window, Save As and overwrite UI, Spectral Viewer readout and Open in Waveform Editor, guide rebuild and standalone manifest; WP-1 is marked `[x]`.** | `waveform_editor/app.py`, `ui/canvas.py`, `ui/controls.py`, `core/preview.py` and tests; `spectral_viewer/{app,ui/controls}.py` and tests; Spectral Viewer guide, Waveform Editor guide, Master Driver card note and CLI reference; README/docs index/presentation rebuilt. Correctness pass: drag selection keeps exact sample frames while the entries round to three decimals; typed entries refresh the canvas shade; Save As refuses the open source path; Play original keeps a dedicated original buffer after 50 edits trim history; `--dry` and `--in-place` hints appear in the status bar and Dry run plan; preview files keep the latest two; empty, missing and failed Spectral Viewer scans clear the readout and disable Export PNG and Open in Waveform Editor. Gate 2026-12-18: compileall, ruff check, ruff format --check, mypy (654 files), bandit 0 High/0 Medium (82 Low), bare pytest 15,552 passed, 2 skipped, 35 deselected, coverage 91.23%; guide check 36 artefacts current; changed-in budget recorded. No push. |
| D19 | 2026-12-18 | **WP-1 Light and Dark UI review fixes readability, layout and launcher defects in the Waveform Editor and Spectral Viewer windows.** Both windows were checked by eye in Light and Dark modes. | Waveform Editor: disabled buttons use `FG_SUB` (primary buttons keep `FG_ON_ACCENT_LOCKED`); edit-row labels are 18 characters wide; View and History use two rows; the audio path entry is full width with Open below; figure, canvas, tick labels and axis labels follow the active theme. `Waveform_Editor.pyw <path>` now opens a file without an edit script (`options_error(..., require_edits=False)` and `WaveformEditorArgs.dry_run` from the shared `DriverHandshake.mode`; no second argv scan in `main`), and a direct launch shows the Dry Run note only when `--dry` is passed. Spectral Viewer: labels are 18 characters wide; the path entry is full width with Browse and Scan below; figure, axis labels, toolbar icons and the file-list scrollbar (`Viewer.Vertical.TScrollbar` in `ttk`) follow the active theme; Export PNG temporarily resets the figure to the white batch-export style before saving, then reapplies the window theme. Shared `styles.BG_TROUGH` is `#8c8c8c` in Light and `#6e6e6e` in Dark, meeting 3:1 contrast on the card in every palette; `ui_rows._scale_kwargs` uses it. Tests updated: `waveform_editor/tests/test_cli_args.py`, `test_cli.py` (direct `--dry` hint), `test_controls.py`, `test_canvas.py`; `spectral_viewer/tests/test_app.py` (Dark scrollbar, Dark export and Dark toolbar icon repaint); `audio_suite_shared/tests/test_styles.py` (BG_TROUGH contrast sweep with state restore). The fresh-eyes pass shared figure theme painting through `_paint_figure`, made the viewer theme helpers private, set the canvas theme at construction, fixed the `test_styles.py` history note, added the toolbar icon repaint assertions and trimmed the CHANGELOG wording. The audit found the unthemed scrollbar, faint trough, themed Dark export and duplicate mode parsing; all four were fixed. The first full run failed `TestRepoHandshakeLock::test_no_handshake_ladder` because `cli_args.py` matched `--dry` directly; the fix reads `handshake.mode == "dry"`, and the final full run passed. Visual checks used a temporary 14 s stereo WAV; the config backup was restored, temp files removed, and both windows closed. Gate 2026-12-18 on the final tree: compileall, ruff check, ruff format --check, bare mypy (654 source files), bandit 0 High/0 Medium (82 Low), bare pytest 15,569 passed, 2 skipped, 35 deselected, coverage 91.24%; guide check 36 artefacts current; changed-in budget recorded (3,966 note lines across 41 versions; +3 `Changed in 3.6.0` note lines, one each in `styles.py`, `ui_rows.py` and `test_styles.py`); `CHANGELOG.md` Fixed entries added. No push. |
