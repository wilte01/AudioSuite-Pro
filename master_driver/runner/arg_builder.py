# Changed in 3.8.0: Tag Field Updater --template; 3.5.1: undo tool skip.
# Changed in 2.4.1: every utility builder emits the shared run-mode and
# start/end handshake; four of them emitted none (F-WP4-1).
# Changed in 3.2.0: the Mood Analyzer entry emits its sub-folder pair (REC-2).
# Changed in 3.2.0: the Album Genre Tagger entry emits its sub-folder pair.
# Changed in 2.4.0: duplicate dispositions and ASX stubs.
# Changed in 4.1.0: W4-8 emits the Duplicate Finder quarantine folder every
# time, including a blank value, so a blank override reaches the window's
# shared store instead of a saved path.
"""
arg_builder.py — Constructs the CLI argument list for each child module.

Returns a list of (toggle_var, manifest, args) tuples that run_modules()
iterates over.  Adding a new module means adding a manifest entry to
the registry (tool_plugin.py) and registering a builder function below.

Changed in 1.0.1: drops the non-functional ``--completeness``/``--detail`` args for
Library Statistics.

Changed in 1.2.0: emits the fingerprinter's ``--musicbrainz`` and
``--write-isrc`` pair.

Changed in 1.3.0: adds the ``spectral_viewer`` entry, which emits
``[path, mode, start, end]`` plus its optional output directory, FFT size and
colour range.
Changed in 2.0.0: adds the ``stem_separator`` entry, which returns an empty
argv when its required output folder or stem selection is missing rather than
launching a run that cannot write (Sprint 6, Item 6.1).  An empty builder
result now stays empty: the driver display flags are appended only to a real
argument list, so "cannot run as configured" is still readable by the caller.

Changed in 2.1.0: a plugin tool's arguments follow the command its manifest declares.
Changed in 2.2.1: ``tag_field_updater`` emits the ``--start/--no-start`` and
``--end/--no-end`` pair like every peer, because its GUI now displays and honours
them (functional backlog U3).

Changed in 2.3.0: builds the duplicate_finder and restoration argv their windows parse
back (F-02, F-08a).

Changed in 2.6.0: adds the ``cue_sheet`` entry, so a batch can schedule the
window that writes the shared folder sheet (F-E8 follow-up).  The Duplicate
Finder entry passes ``--exact``, so the card's exact-matching choice reaches
the run (F-E9).

Changed in 2.8.0: the refinery entry emits ``--broadband-engine neural`` and
``--denoise-amount`` when the run selects the neural engine, so the child runs
the denoise the Driver was configured for instead of its spectral default.  It
also emits ``--hum-auto`` (or ``--hum-frequency`` for a manual override) when
the hum stage is on, so the child measures the same hum the card shows, and
``--profile-auto`` (or the card's ``--noise-start``/``--noise-end`` region) so
the spectral gate measures the same profile window the card shows.

Changed in 2.3.1 (U-03, released in 2.6.0): drops the five DSP tools' builders
with their cards, and with them the one tool-specific display-flag exception.

Changed in 3.2.0: Genre Sync receives the scope pair after its display
flags, because its parser reads a fixed positional block first.

Changed in 3.2.0: the Refinery entry emits ``--recursive``/``--no-recursive``
from the Refine tab's variable (REC-3).

Changed in 3.4.0: every utility entry emits the options its card offers, so a
batch and a hand run configure one run: the CUE sheet's target and album
fields, the Library Statistics scan mode and Camelot tick, the Track Splitter's
naming pattern, the Spectral Viewer's colour map, the Spectral Repair's
selection and analysis window, and the Tag Field Updater's filename source.

Changed in 3.6.0: builds the waveform editor argv from its saved edit script
and output options (WP-1).

Changed in 3.7.0: the Stem Separator entry emits the model's stem list (six
for htdemucs_6s, four for the other models), ``--two-stem`` in two-stem mode,
and the format, bit-depth and sample-rate choices (WP-6).

Changed in 4.1.0: the ReplayGain Analyzer entry emits the card's lossless MP3
gain switch as ``--apply-gain`` or ``--no-apply-gain`` (W3-2).

Changed in 4.1.0: the Spectral Repair entry falls back to the shared parameter
definition's defaults instead of copied literals (W4-2).

Changed in 4.1.0: the Tag Field Updater entry sends its fill choice explicitly
for the run, so an omitted flag never lets the window substitute a saved
preference (W4-3).

Changed in 4.1.0: the Library Statistics entry maps its Scan Mode through the
shared parameter definition, sends the Camelot switch explicitly in both
directions, and builds its export flags from the shared export metadata (W4-9).

Changed in 4.1.0: the Artwork Extractor entry reads its sidecar name, force and
scope settings through the shared parameter definition and flags (W4-10).

Changed in 4.1.0: the Pitch / Time entry reads its mode and value through the
shared parameter definition and emits only the selected mode flag (W4-12).

Changed in 4.1.0: the Waveform Editor entry emits its edit script, output
folder, format and in-place switch explicitly, with the shared defaults, so a
false card value overrides a saved true setting (W4-6).

Changed in 4.1.0: the Audio Joiner entry resolves the card's segment order
against the folder and sends the order, output, gap, crossfade and copy choices
explicitly (empty ones included), so a saved window preference never replaces
the card's values (W4-4).  Stem Separator uses the shared stem rule (W4-5).

Changed in 4.1.0: the CUE Sheet Generator entry normalizes the card's sheet
file and album fields and sends all three options explicitly, empty values
included, so a saved window preference never replaces the card's values
(W4-11).
Changed in 4.1.0: the ASX Playlist Extractor entry builds its scope flag from
the shared parameter definition (W4-14).
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from typing import Any

from artwork_extractor.core import parameters as artwork_parameters
from asx_extractor.core import parameters as asx_parameters
from audio_joiner.core.join import available_order
from audio_refinery.core.models import AUTO_STAGES as AUTO_STAGES
from audio_refinery.core.models import REFINERY_STAGES as REFINERY_STAGES
from audio_suite_shared.tool_plugin import (
    ToolManifest,
    get_registry,
    utility_tab_manifests,
)
from cue_sheet.core import parameters as cue_sheet_parameters
from duplicate_finder.core.disposition import (
    DEFAULT_DISPOSITION as DEFAULT_DISPOSITION,
)
from library_stats.core import parameters as library_stats_parameters
from music_format_converter.core.encoding_options import (
    RESAMPLER,
    EncodingOptions,
    parse_bitrate,
    validation_errors,
)
from noise_reduction.core.models import (
    RNNOISE_ENGINE,
    SPECTRAL_ENGINE,
    normalise_broadband_engine,
)
from pitch_time.core import parameters as pitch_time_parameters
from spectral_repair.core import parameters as spectral_parameters
from stem_separator.core.models import SIX_STEM_NAMES, selected_stems

from ..state.app_state import AppState


class BlockedArgs(list[str]):
    """An empty argument list that remembers why the step cannot run.

    The list stays equal to ``[]`` for callers that treat an empty list as
    "not configured", while the launch gate reads ``reason`` and names the
    missing field instead of printing a generic sentence.
    """

    def __init__(self, reason: str) -> None:
        super().__init__()
        self.reason = reason


class _AlwaysOn:
    """Placeholder toggle that is always truthy — no tkinter dependency."""

    def get(self) -> bool:
        return True


_ALWAYS_ON = _AlwaysOn()

_ToggleVar = tk.BooleanVar | _AlwaysOn


def _driver_display_flags(
    logs_var: tk.BooleanVar, parallel_var: tk.BooleanVar
) -> list[str]:
    """Return display-only handshake flags mirroring driver orchestration.

    Children show these states on their Run Controls panel but keep the
    controls inert — Clear Logs and Parallel are executed by the driver,
    never by the child. ``--parallel-run`` is deliberately distinct from
    the tool-specific ``--parallel`` worker flag used by BPM/Key.
    """
    return [
        "--clear-logs" if logs_var.get() else "--no-clear-logs",
        "--parallel-run" if parallel_var.get() else "--no-parallel-run",
    ]


def build_enrich_args(
    state: AppState,
) -> list[tuple[_ToggleVar, ToolManifest, list[str]]]:
    """Return argument specs for all Enrich-tab modules (tag/metadata tools)."""
    path = state.dir_path.get()
    mode_flag = "--live" if state.global_mode.get() == "Live Update" else "--dry"
    start_flag = "--start" if state.auto_start.get() else "--no-start"
    end_flag = "--end" if state.auto_end.get() else "--no-end"

    specs: list[tuple[_ToggleVar, ToolManifest, list[str]]] = []
    registry = get_registry()
    for manifest in registry.driver_by_category("enrich"):
        toggle = state.module_toggles[manifest.id]
        args = _build_enrich_tool_args(
            manifest.id, path, mode_flag, start_flag, end_flag, state
        )
        specs.append((toggle, manifest, args))
    return specs


def _build_plugin_tool_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
) -> list[str]:
    """Return the argument list every plugin tool is launched with.

    A plugin declares no argument builder of its own — the driver cannot read
    a third-party tool's options — so the contract is the same four-flag
    grammar the shared ``_apply_driver_cli_args`` base parses: the directory,
    the run mode, and the auto-start/auto-end pair.  A plugin that ignores a
    flag ignores it explicitly; it is never launched with an empty list, which
    the launch gate would report as an unconfigured module (D128).

    Args:
        path: The directory the driver is pointed at.
        mode_flag: ``--live`` or ``--dry``.
        start_flag: ``--start`` or ``--no-start``.
        end_flag: ``--end`` or ``--no-end``.

    Returns:
        The four arguments, in the order every first-party builder uses.
    """
    return [path, mode_flag, start_flag, end_flag]


def _build_enrich_tool_args(
    tool_id: str,
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    """Return the CLI argument list for a single enrich tool."""
    manifest = get_registry().get(tool_id)
    if manifest is not None and manifest.plugin:
        return _build_plugin_tool_args(path, mode_flag, start_flag, end_flag)
    builders: dict[str, Callable[[], list[str]]] = {
        "scrubber": lambda: [
            path,
            "0",
            mode_flag,
            start_flag,
            end_flag,
            "--preserve-lyrics"
            if state.scrubber_preserve_lyrics.get()
            else "--no-preserve-lyrics",
            "--preserve-album-artist"
            if state.scrubber_preserve_album_artist.get()
            else "--no-preserve-album-artist",
            "--preserve-embedded-art"
            if state.scrubber_preserve_embedded_art.get()
            else "--no-preserve-embedded-art",
            "--recursive" if state.scrubber_recursive.get() else "--no-recursive",
        ],
        "replaygain": lambda: [
            path,
            state.rg_lufs.get(),
            mode_flag,
            start_flag,
            end_flag,
            "--recursive" if state.rg_recursive.get() else "--no-recursive",
            "--tag-mode",
            state.rg_tag_mode.get(),
            "--apply-gain" if state.rg_apply_gain.get() else "--no-apply-gain",
        ],
        "album_genre": lambda: [
            path,
            mode_flag,
            start_flag,
            end_flag,
            "--coverage",
            state.album_genre_coverage.get(),
            "--recursive" if state.album_genre_recursive.get() else "--no-recursive",
        ],
        "genre_sync": lambda: [
            path,
            "0",
            mode_flag,
            start_flag,
            end_flag,
        ],
        "bpm": lambda: _build_bpm_args(path, mode_flag, start_flag, end_flag, state),
        "lyrics_manager": lambda: _build_lyrics_args(
            path, mode_flag, start_flag, end_flag, state
        ),
        "tempo": lambda: _build_tempo_args(
            path, mode_flag, start_flag, end_flag, state
        ),
        "key": lambda: _build_key_args(path, mode_flag, start_flag, end_flag, state),
        "fingerprinter": lambda: (
            [
                path,
                mode_flag,
                start_flag,
                end_flag,
                "--lookup" if state.fingerprinter_lookup.get() else "--no-lookup",
                "--write-tags"
                if state.fingerprinter_write_tags.get()
                else "--no-write-tags",
                "--write-mbids"
                if state.fingerprinter_write_mbids.get()
                else "--no-write-mbids",
                "--musicbrainz"
                if state.fingerprinter_musicbrainz.get()
                else "--no-musicbrainz",
                "--write-isrc"
                if state.fingerprinter_write_isrc.get()
                else "--no-write-isrc",
                # Changed in 4.1.0: W2-6 emits the card's new switches.
                "--submit-isrc"
                if state.fingerprinter_submit_isrc.get()
                else "--no-submit-isrc",
                "--album-mode"
                if state.fingerprinter_album_mode.get()
                else "--no-album-mode",
                "--threshold",
                state.fingerprinter_threshold.get(),
                "--max-length",
                state.fingerprinter_max_length.get(),
                "--recursive"
                if state.fingerprinter_recursive.get()
                else "--no-recursive",
            ]
            + (
                ["--fpcalc", state.fingerprinter_fpcalc.get()]
                if state.fingerprinter_fpcalc.get()
                else []
            )
            + (
                ["--mbid-region", state.fingerprinter_mbid_region.get()]
                if state.fingerprinter_mbid_region.get()
                else []
            )
        ),
        "mood_analyzer": lambda: _build_mood_analyzer_args(
            path, mode_flag, start_flag, end_flag, state
        ),
        "art": lambda: [
            path,
            mode_flag,
            start_flag,
            end_flag,
            "--embed-size",
            state.art_res.get(),
            "--purge" if state.art_purge.get() else "--no-purge",
            "--min-dimension",
            state.art_min_dim.get(),
            "--match-threshold",
            state.art_match_threshold.get(),
            # Changed in 3.3.0: the scope pair, read by the tool's parser
            # wherever it appears.
            "--recursive" if state.art_sync_recursive.get() else "--no-recursive",
        ],
    }
    builder = builders.get(tool_id)
    if builder is None:
        return []
    args = builder() + _driver_display_flags(state.clear_logs_var, state.parallel_var)
    if tool_id == "genre_sync":
        # Genre Sync reads the scope pair after the fixed positional block,
        # so it must follow the display flags, not sit beside the folder.
        args.append(
            "--recursive" if state.genre_sync_recursive.get() else "--no-recursive"
        )
    return args


def build_utility_args(
    state: AppState,
) -> list[tuple[_ToggleVar, ToolManifest, list[str]]]:
    """Return argument specs for Utility-tab modules."""
    path = state.dir_path.get()
    mode_flag = "--live" if state.util_global_mode.get() == "Live Update" else "--dry"
    start_flag = "--start" if state.util_auto_start.get() else "--no-start"
    end_flag = "--end" if state.util_auto_end.get() else "--no-end"

    specs: list[tuple[_ToggleVar, ToolManifest, list[str]]] = []
    registry = get_registry()
    for manifest in utility_tab_manifests(registry.driver_by_category("utility")):
        toggle = state.module_toggles[manifest.id]
        args = _build_utility_tool_args(
            manifest.id, path, mode_flag, start_flag, end_flag, state
        )
        specs.append((toggle, manifest, args))
    return specs


def _build_utility_tool_args(
    tool_id: str,
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    """Return the CLI argument list for a single utility tool."""
    manifest = get_registry().get(tool_id)
    if manifest is not None and manifest.plugin:
        return _build_plugin_tool_args(path, mode_flag, start_flag, end_flag)
    builders: dict[str, Callable[[], list[str]]] = {
        "converter": lambda: _build_converter_args(
            path, mode_flag, start_flag, end_flag, state
        ),
        # Changed in 2.6.0: the CUE exporter is schedulable as a batch step
        # (F-E8 follow-up).
        # Changed in 3.4.0: its sheet target and album fields travel when the
        # card holds them, so the batch writes the sheet the card describes.
        # Changed in 4.1.0: W4-11 always emits all three options, normalized,
        # so a blank card value overrides a saved setting instead of falling
        # back to it.
        "cue_sheet": lambda: _build_cue_sheet_args(
            state, path, mode_flag, start_flag, end_flag
        ),
        # Changed in 2.6.0: the Artwork Extractor's batch step.  Its three
        # options are passed explicitly, so the window's controls show the
        # values the run used rather than the window's own defaults.
        "artwork": lambda: _build_artwork_args(
            state, path, mode_flag, start_flag, end_flag
        ),
        # Changed in 4.1.0: W4-14 builds the scope flag from the shared
        # parameter definition, normalized so the card's choice is explicit.
        "asx_extractor": lambda: [
            path,
            "--mode",
            "Execute Extraction (Permanent)"
            if state.util_global_mode.get() == "Live Update"
            else "Dry Run (Simulated)",
            start_flag,
            end_flag,
            asx_parameters.RECURSIVE_ON_FLAG
            if asx_parameters.normalize_recursive(state.asx_recursive.get())
            else asx_parameters.RECURSIVE_OFF_FLAG,
        ],
        "album_art_normalizer": lambda: [
            path,
            "0",
            mode_flag,
            start_flag,
            end_flag,
            "--size",
            state.art_normalizer_size.get(),
            "--recursive" if state.art_normalizer_recursive.get() else "--no-recursive",
        ],
        "cd_ripper": lambda: _build_cd_ripper_args(
            state, mode_flag, start_flag, end_flag
        ),
        # Changed in 3.4.0: the card's Scan Mode names the window's three
        # modes, and each maps to the flag that selects it there: Incremental
        # Scan reads the cache, Full Scan rebuilds it and Direct Scan uses no
        # cache at all.
        "library_stats": lambda: _build_library_stats_args(
            state, path, mode_flag, start_flag, end_flag
        ),
        "track_splitter": lambda: _build_track_splitter_args(
            path, mode_flag, start_flag, end_flag, state
        ),
        "audio_joiner": lambda: _build_audio_joiner_args(
            path, mode_flag, start_flag, end_flag, state
        ),
        # Changed in 2.7.0: the pitch/time tool emits one mode, never both, so
        # a card launch cannot ask for two modes at once (F-S4).
        # Changed in 4.1.0: W4-12 normalizes the mode and value through the
        # shared parameter definition (D1).
        "pitch_time": lambda: _build_pitch_time_args(
            state, path, mode_flag, start_flag, end_flag
        ),
        "spectral_viewer": lambda: _build_spectral_viewer_args(
            path, mode_flag, start_flag, end_flag, state
        ),
        # Changed in 3.6.0: the waveform editor's saved edit script and output
        # rules (WP-1).
        "waveform_editor": lambda: _build_waveform_editor_args(
            path, mode_flag, start_flag, end_flag, state
        ),
        # Changed in 3.0.0: the spectral repair editor's saved operation
        # (F-M2 order #5).
        # Changed in 3.4.0: the selection's edges, the heal method and the FFT
        # size travel with the operation, so the batch repeats the edit the
        # card shows rather than the tool's own defaults.
        "spectral_repair": lambda: [
            path,
            mode_flag,
            start_flag,
            end_flag,
            "--op",
            state.spectral_repair_op.get() or spectral_parameters.OPERATION.default,
            "--band",
            state.spectral_repair_band.get() or spectral_parameters.BAND.default,
            "--db",
            state.spectral_repair_db.get()
            or f"{spectral_parameters.ATTENUATION.default:g}",
            "--start-s",
            state.spectral_repair_start.get() or spectral_parameters.TIME_START.default,
            "--end-s",
            state.spectral_repair_end.get() or spectral_parameters.TIME_END.default,
            "--method",
            state.spectral_repair_method.get() or spectral_parameters.METHOD.default,
            "--n-fft",
            state.spectral_repair_n_fft.get()
            or f"{spectral_parameters.N_FFT.default:g}",
        ],
        # Changed in 3.4.0: a blank destination blocks the step, as the window's
        # own run does; it sends no ``--output-dir`` at all.
        "file_reorganizer": lambda: _build_file_reorganizer_args(
            path, mode_flag, start_flag, end_flag, state
        ),
        # Changed in 3.4.0: the card's Tag from Filenames block reaches the
        # window, whose parser reads one ``--pattern`` per line in box order,
        # the saved group's name and the write mode.
        "tag_field_updater": lambda: _build_tag_field_updater_args(
            path, mode_flag, start_flag, end_flag, state
        ),
        "tag_editor": lambda: [path, mode_flag, start_flag, end_flag],
        "stem_separator": lambda: _build_stem_separator_args(
            path, mode_flag, start_flag, end_flag, state
        ),
        "duplicate_finder": lambda: _build_duplicate_finder_args(
            path, mode_flag, start_flag, end_flag, state
        ),
        "restoration": lambda: _build_restoration_args(
            path, mode_flag, start_flag, end_flag, state
        ),
        # Changed in 2.5.0: the channel utility's rule and parameters (F-E6).
        "channel_tools": lambda: _build_channel_tools_args(
            path, mode_flag, start_flag, end_flag, state
        ),
    }
    builder = builders.get(tool_id)
    if builder is None:
        return BlockedArgs("This utility produced no launcher arguments.")
    args = builder()
    # An empty list is the builder's "this tool cannot run as configured"
    # answer, and the caller and the card both read it as such.  Appending the
    # display flags would make it non-empty, so a tool with a missing required
    # field would launch with flags that name no directory.
    if not args:
        if isinstance(args, BlockedArgs):
            return args
        return BlockedArgs("This utility produced no launcher arguments.")
    return args + _driver_display_flags(state.util_clear_logs_var, state.parallel_var)


def _build_file_reorganizer_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    """Return the File Reorganizer's argv from the card's controls.

    A blank destination returns an empty list: the window's own run stops with
    "No Destination", so launching would open a window only to refuse the run.
    The launch gate reports the module instead, and only a real folder travels
    as ``--output-dir``.
    """
    output = state.file_reorg_output_dir.get().strip()
    if not output:
        # Changed in 4.1.0: W2-2 uses the canonical destination label.
        return BlockedArgs(
            "Destination Directory is required — choose a destination folder."
        )
    args = [path, mode_flag, start_flag, end_flag, "--output-dir", output]
    args += ["--action", state.file_reorg_action.get()]
    if state.file_reorg_specific_pattern.get():
        args += ["--specific-pattern", state.file_reorg_specific_pattern.get()]
    if state.file_reorg_various_pattern.get():
        args += ["--various-pattern", state.file_reorg_various_pattern.get()]
    return args


def _build_tag_field_updater_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    """Return the Tag Field Updater's argv from the card's controls.

    The pattern box holds one pattern per line, in the order the window tries
    them, so each non-blank line travels as its own ``--pattern``.  The saved
    group's name travels too, so the window's combo names the set the batch used.

    A ticked filename source with an empty box returns an empty list.  The
    window refuses that run with a warning, so launching it would spend a
    window open on a batch step that writes nothing; the launch gate reports
    the module instead.
    """
    args = [path, mode_flag, start_flag, end_flag]
    template = state.tag_field_updater_rule_template.get().strip()
    if template:
        args += ["--template", template]
        # Changed in 4.1.0: send the card's fill choice explicitly for this run
        # even when it is the default, so the window never substitutes the
        # saved preference for the value the batch shows (W4-3).
        args.append(
            "--only-fill-blanks"
            if state.tag_field_updater_only_fill_blanks.get()
            else "--overwrite"
        )
        return args
    if state.tag_field_updater_filename_mode.get():
        patterns = [
            line.strip()
            for line in state.tag_field_updater_patterns.get().splitlines()
            if line.strip()
        ]
        if not patterns:
            return BlockedArgs(
                "Filename patterns are required when Tag from filenames is ticked."
            )
        for pattern in patterns:
            args += ["--pattern", pattern]
    group = state.tag_field_updater_action_group.get().strip()
    if group:
        args += ["--action-group", group]
    # Changed in 4.1.0: send the card's fill choice explicitly for this run
    # (W4-3).
    args.append(
        "--only-fill-blanks"
        if state.tag_field_updater_only_fill_blanks.get()
        else "--overwrite"
    )
    return args


def _build_converter_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    output_format = state.converter_output_format.get()
    quality = state.converter_quality.get()
    sample_rate = state.converter_sample_rate.get()
    bit_depth = state.converter_bit_depth.get()
    bitrate_text = state.converter_bitrate_kbps.get().strip()
    try:
        bitrate = parse_bitrate(bitrate_text)
    except ValueError as exc:
        return BlockedArgs(str(exc))
    rate_mode = state.converter_rate_mode.get().strip() or "auto"
    resampler = state.converter_resampler.get().strip() or RESAMPLER
    copy_stream = bool(state.converter_copy_stream.get())
    overwrite = state.converter_overwrite.get().strip() or "replace"
    options = EncodingOptions(
        quality=quality,
        bitrate_kbps=bitrate,
        rate_mode=rate_mode,
        resampler=resampler,
        copy=copy_stream,
        overwrite=overwrite,
        sample_rate=sample_rate,
        bit_depth=bit_depth,
        dither=bool(state.converter_dither.get()),
    )
    errors = validation_errors(options, output_format)
    if errors:
        return BlockedArgs(errors[0])
    args = [
        path,
        output_format,
        mode_flag,
        start_flag,
        end_flag,
        "--quality",
        quality,
    ]
    if sample_rate != "source":
        args += ["--sample-rate", sample_rate]
    if bit_depth != "auto":
        args += ["--bit-depth", bit_depth]
    if bitrate is not None:
        args += ["--bitrate", str(bitrate)]
    if rate_mode != "auto":
        args += ["--rate-mode", rate_mode]
    if resampler != RESAMPLER:
        args += ["--resampler", resampler]
    if copy_stream:
        args.append("--copy")
    if overwrite != "replace":
        args += ["--overwrite", overwrite]
    if state.converter_normalize_mp3.get():
        args.append("--normalize-mp3")
    # Changed in 3.4.0: the card's dither switch. Dither is on by default in
    # the window, so only a cleared switch travels, as the parser's tri-state
    # expects.
    if not state.converter_dither.get():
        args.append("--no-dither")
    args += ["--target-lufs", state.converter_target_lufs.get()]
    if state.converter_delete_originals.get():
        args.append("--delete-originals")
    if state.converter_output_dir.get():
        args.extend(["--output-dir", state.converter_output_dir.get()])
    return args


def build_refinery_args(
    state: AppState, config: Any
) -> list[tuple[_ToggleVar, ToolManifest, list[str]]]:
    """Return the single argument spec for Audio Refinery.

    config is an audio_refinery.core.models.StageConfig instance,
    populated directly from the embedded setup UI.

    Changed in 3.0.0: a non-empty ``config.plugins`` chain is written as a preset
    and passed with ``--plugin-state``, so the child renders the same slots,
    bypass bits, overrides and saved state the panel shows (F-M1).
    """
    registry = get_registry()
    manifest = registry.get("audio_refinery")
    if manifest is None:
        return []

    source = state.refinery_source.get()
    output = state.refinery_output.get()

    stage_map = [(getattr(config, field), name) for field, name in REFINERY_STAGES]
    active_stages = ",".join(s for enabled, s in stage_map if enabled)

    p = config.enhance_params
    d = config.declick_params
    t = config.trim_params
    n = config.normalise_params
    nr = config.noise_reduction_params

    args: list[str] = [
        "--source",
        source,
        # Changed in 3.2.0: the Refine tab's Include subfolders choice reaches
        # the child (REC-3).  It is emitted as the named pair, like every other
        # card's scope, so the child is told the mode either way rather than
        # inheriting whatever its own default happens to be.
        "--recursive" if state.refinery_recursive.get() else "--no-recursive",
        "--stages",
        active_stages,
        "--preset",
        p.preset,
        "--target-lufs",
        str(n.target_lufs),
        "--tolerance",
        str(n.tolerance),
        "--true-peak",
        str(n.true_peak),
        "--lra",
        str(n.lra),
        "--normalise-mode",
        n.mode,
        # Changed in 2.5.0: album mode is only emitted when it is on, so every
        # existing run's argument list is unchanged (F-E1).
        *(["--album-mode"] if n.album_mode else []),
        # Changed in 2.6.0: a peak target is emitted only when it is chosen,
        # so every existing run's argument list is byte-identical (F-E2).
        *(
            ["--target-mode", "peak", "--target-peak", str(n.target_peak_dbtp)]
            if n.target_mode == "peak"
            else []
        ),
        "--sensitivity",
        str(d.sensitivity),
        "--width",
        str(d.max_width_ms),
        "--threshold",
        str(t.threshold),
    ]
    if t.apply_fade:
        args.append("--fade")
        args.extend(["--fade-in", str(t.fade_in_ms)])
        args.extend(["--fade-out", str(t.fade_out_ms)])
    # Changed in 2.5.0: an exact trim range is emitted only when it is on, so
    # every silence-trim run's argument list is unchanged (F-E3).
    if t.mode == "exact":
        args.extend(["--trim-mode", "exact"])
        if t.start_ms is not None:
            args.extend(["--trim-start", str(t.start_ms)])
        if t.end_ms is not None:
            args.extend(["--trim-end", str(t.end_ms)])
        if t.duration_ms is not None:
            args.extend(["--trim-duration", str(t.duration_ms)])
        if t.copy_mode:
            args.append("--trim-copy")
    if nr.reduce_hum:
        args.append("--reduce-hum")
        # Changed in 2.8.0: the Driver passes the hum mode it is configured for.
        # Auto is the child's default, so only its two overrides are emitted;
        # a fixed cascade sends --hum-frequency.
        if getattr(nr, "hum_auto", False):
            args.append("--hum-auto")
        else:
            args.extend(["--hum-frequency", str(nr.hum_frequency)])
    if nr.reduce_broadband:
        args.append("--reduce-broadband")
        # Changed in 2.8.0: the profile window is measured per file unless the
        # card names its own region - emitting the region unconditionally would
        # turn detection off on every run.  Only a gating run carries them, the
        # way only a hum run carries the hum mode.
        if nr.profile_auto:
            args.append("--profile-auto")
        else:
            args.extend(
                [
                    "--noise-start",
                    str(nr.noise_start_ms),
                    "--noise-end",
                    str(nr.noise_end_ms),
                ]
            )
    args.extend(
        [
            "--hum-harmonics",
            str(nr.hum_harmonics),
            "--hum-quality",
            str(nr.hum_quality),
            "--gate-threshold",
            str(nr.gate_threshold_db),
        ]
    )
    # Changed in 2.8.0: the neural engine and its blend reach the child.  A
    # spectral run emits neither flag, so its argument list is unchanged - the
    # child's own defaults are the spectral gate at 100 %.  Without this a
    # Driver run configured for the neural engine launched a spectral one and
    # the denoise the user chose silently did not happen.
    # Changed in 3.6.0: DPDFNet is emitted the same way, and the 16-bit opt-in
    # is emitted only for RNNoise, whose output is the one capped at 16 bits.
    if nr.reduce_broadband:
        engine = normalise_broadband_engine(nr.broadband_engine)
        if engine != SPECTRAL_ENGINE:
            args.extend(["--broadband-engine", engine])
            args.extend(["--denoise-amount", f"{nr.neural_amount * 100:g}"])
            if engine == RNNOISE_ENGINE and nr.allow_16bit_output:
                args.append("--allow-16bit-output")
    # Changed in 2.7.0: EQ bands are emitted only when the stage is on and the
    # rack is not bypassed, so every existing run's argument list is unchanged
    # (F-S1).  A bypassed rack keeps its bands in a preset and sends none.
    if config.eq and not config.eq_params.bypass:
        for band in config.eq_params.bands:
            args.extend(["--eq-band", band.describe()])
    # Changed in 2.7.0: the dynamics stage's settings reach the child (F-S2).
    if config.dynamics:
        comp = config.compressor_params
        lim = config.limiter_params
        args.extend(
            [
                "--comp-threshold",
                str(comp.threshold_db),
                "--comp-ratio",
                str(comp.ratio),
                "--comp-attack",
                str(comp.attack_ms),
                "--comp-release",
                str(comp.release_ms),
                "--comp-makeup",
                str(comp.makeup_db),
                "--limiter-ceiling",
                str(lim.ceiling_dbtp),
                "--limiter-lookahead",
                str(lim.lookahead_ms),
                "--limiter-release",
                str(lim.release_ms),
            ]
        )
    # Changed in 2.9.0: Best Audio's per-stage selection reaches the child, in
    # the declared order and never as the bulk flag, so a Driver run and a typed
    # command configure one run.  An empty list emits nothing, which keeps every
    # existing argument list byte-identical (contract rule A6).
    # The declared order is the pipeline's, not the tuple's: a hand-built
    # config can hold any order, and the child must be configured the same way
    # whichever surface wrote the selection.
    selected = set(getattr(config, "auto_stages", ()))
    for stage in AUTO_STAGES:
        if stage in selected:
            args.extend(["--auto-stage", stage])
    # Changed in 3.0.0: the plugin chain the Refine tab's panel built (F-M1).
    # A chain's saved state and parameter overrides cannot be spelled as flags,
    # so it travels as a preset file; writing it here keeps the file exactly the
    # chain this launch is about, with no assumption about who saved it when.
    # An explicit empty chain is --no-plugins, which clears any chain an older
    # preset left behind; no chain at all emits nothing.
    from audio_refinery.core import plugins as plugin_stage

    chain = getattr(config, "plugins", None)
    if chain is not None and len(chain):
        preset = plugin_stage.save_chain_preset(chain)
        if preset is not None:
            args.extend(["--plugin-state", str(preset)])
    elif chain is not None:
        args.append("--no-plugins")
    if output:
        args.extend(["--output", output])
    if state.global_mode.get() == "Dry Run":
        args.append("--dry")
    if state.refinery_auto_start.get():
        args.append("--auto-start")
    if state.refinery_auto_end.get():
        args.append("--auto-end")

    # Display flags (audit M12b + iteration-8 C5 decision): the Refine tab
    # shows Clear Logs but hides the Parallel checkbox, so only the clear-logs
    # flag is emitted and it must read the Refine tab's own binding
    # (`state.clear_logs_var`), never the Utility tab's. The parallel display
    # flags are not emitted at all — the child keeps its own default.
    args.append("--clear-logs" if state.clear_logs_var.get() else "--no-clear-logs")

    always_on = _ALWAYS_ON
    return [(always_on, manifest, args)]


def _base_tokens(
    path: str, mode_flag: str, start_flag: str, end_flag: str
) -> list[str]:
    """Return the positional prefix shared by most enrich/utility tools."""
    return [path, "0", mode_flag, start_flag, end_flag]


def _build_bpm_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    args = _base_tokens(path, mode_flag, start_flag, end_flag)
    args.extend(
        [
            "--bpm-min",
            state.bpm_range_min.get(),
            "--bpm-max",
            state.bpm_range_max.get(),
            "--duration",
            state.bpm_duration.get(),
        ]
    )
    if state.bpm_parallel.get():
        args.append("--parallel")
    else:
        args.append("--no-parallel")
    args.extend(["--workers", state.bpm_workers.get()])
    args.append("--recursive" if state.bpm_recursive.get() else "--no-recursive")
    return args


def _build_lyrics_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    args = _base_tokens(path, mode_flag, start_flag, end_flag)
    args.extend(
        [
            "--provider",
            state.lyrics_provider.get(),
            "--request-timeout",
            state.lyrics_request_timeout.get(),
            "--skip-existing"
            if state.lyrics_skip_existing.get()
            else "--no-skip-existing",
            "--plain-fallback"
            if state.lyrics_plain_fallback.get()
            else "--no-plain-fallback",
        ]
    )
    if state.lyrics_parallel.get():
        args.append("--parallel")
    else:
        args.append("--no-parallel")
    args.extend(["--workers", state.lyrics_workers.get()])
    args.append("--recursive" if state.lyrics_recursive.get() else "--no-recursive")
    return args


def _build_key_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    args = _base_tokens(path, mode_flag, start_flag, end_flag)
    args.extend(
        [
            "--duration",
            state.key_duration.get(),
        ]
    )
    if state.key_parallel.get():
        args.append("--parallel")
    else:
        args.append("--no-parallel")
    args.extend(["--workers", state.key_workers.get()])
    args.append("--recursive" if state.key_recursive.get() else "--no-recursive")
    return args


def _build_mood_analyzer_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    args = _base_tokens(path, mode_flag, start_flag, end_flag)
    args.extend(
        [
            "--duration",
            state.mood_duration.get(),
        ]
    )
    if state.mood_parallel.get():
        args.append("--parallel")
    else:
        args.append("--no-parallel")
    args.extend(["--workers", state.mood_workers.get()])
    args.append("--recursive" if state.mood_recursive.get() else "--no-recursive")
    return args


def _build_tempo_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    """Return the CLI argument list for Tempo Analyzer, scope pair last."""
    args = _base_tokens(path, mode_flag, start_flag, end_flag)
    args.extend(["--scheme", state.tempo_scheme.get()])
    args.append("--recursive" if state.tempo_recursive.get() else "--no-recursive")
    return args


def _build_cue_sheet_args(
    state: Any,
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
) -> list[str]:
    """Build one CUE Sheet Generator run from the card's shared settings."""
    args = [path, mode_flag, start_flag, end_flag]
    for spec, attr, flag in (
        (
            cue_sheet_parameters.SHEET_FILE,
            "cue_sheet_output",
            cue_sheet_parameters.SHEET_FILE_FLAG,
        ),
        (
            cue_sheet_parameters.ALBUM_TITLE,
            "cue_sheet_album_title",
            cue_sheet_parameters.ALBUM_TITLE_FLAG,
        ),
        (
            cue_sheet_parameters.ALBUM_ARTIST,
            "cue_sheet_album_artist",
            cue_sheet_parameters.ALBUM_ARTIST_FLAG,
        ),
    ):
        value = cue_sheet_parameters.normalize_value(
            spec.key, getattr(state, attr).get()
        )
        args.extend([flag, value])
    return args


def _build_pitch_time_args(
    state: Any,
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
) -> list[str]:
    """Build one Pitch / Time run from the card's shared settings."""
    mode = pitch_time_parameters.normalize_value(
        pitch_time_parameters.MODE.key, state.pitch_time_mode.get()
    )
    args = [path, mode_flag, start_flag, end_flag]
    if mode == pitch_time_parameters.MODE_PITCH:
        value = pitch_time_parameters.normalize_value(
            pitch_time_parameters.SEMITONES.key, state.pitch_time_semitones.get()
        )
        args.extend([pitch_time_parameters.SEMITONES_FLAG, value])
    else:
        value = pitch_time_parameters.normalize_value(
            pitch_time_parameters.RATE.key, state.pitch_time_rate.get()
        )
        args.extend([pitch_time_parameters.RATE_FLAG, value])
    return args


def _build_artwork_args(
    state: Any,
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
) -> list[str]:
    """Build one Artwork Extractor run from the card's shared settings."""
    raw_name = state.artwork_sidecar_name.get()
    problem = artwork_parameters.sidecar_name_error(raw_name)
    if problem:
        return BlockedArgs(problem)
    sidecar_name = artwork_parameters.normalize_value(
        artwork_parameters.SIDECAR_NAME.key, raw_name
    )
    force = artwork_parameters.normalize_value(
        artwork_parameters.FORCE.key, state.artwork_force.get()
    )
    recursive = artwork_parameters.normalize_value(
        artwork_parameters.RECURSIVE.key, state.artwork_recursive.get()
    )
    return [
        path,
        mode_flag,
        start_flag,
        end_flag,
        artwork_parameters.NAME_FLAG,
        sidecar_name,
        artwork_parameters.FORCE_ON_FLAG
        if force
        else artwork_parameters.FORCE_OFF_FLAG,
        artwork_parameters.RECURSIVE_ON_FLAG
        if recursive
        else artwork_parameters.RECURSIVE_OFF_FLAG,
    ]


def _build_library_stats_args(
    state: Any,
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
) -> list[str]:
    """Build one Library Statistics run from the card's shared settings."""
    args = [
        path,
        mode_flag,
        start_flag,
        end_flag,
        library_stats_parameters.launcher_mode_flag(
            state.library_stats_incremental.get()
        ),
        library_stats_parameters.camelot_flag(state.library_stats_camelot.get()),
    ]
    for key in library_stats_parameters.EXPORT_KEYS:
        variable = getattr(state, library_stats_parameters.STATE_VARIABLES[key])
        value = variable.get()
        if value:
            args.extend([library_stats_parameters.EXPORT_FLAGS[key], value])
    return args


def _build_duplicate_finder_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    """Return the CLI argument list for the Duplicate Finder.

    Changed in 4.1.0: W4-8 emits all four options explicitly.  The quarantine
    folder is always passed, even when blank, so the run overrides a saved path
    in the window's shared store (and a delete or ASX-stub batch cannot fall
    back to one).
    """
    disposition = state.duplicate_disposition.get() or DEFAULT_DISPOSITION
    quarantine = state.duplicate_quarantine_dir.get().strip()
    return [
        path,
        mode_flag,
        start_flag,
        end_flag,
        "--on-duplicate",
        disposition,
        "--threshold",
        state.duplicate_threshold.get(),
        "--exact",
        state.duplicate_exact_mode.get() or "off",
        "--quarantine-dir",
        quarantine,
    ]


def _build_channel_tools_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    """Return the CLI argument list for Channel Tools.

    The rule and every parameter are emitted explicitly, so the child displays
    the same operation the card showed instead of falling back to its own
    defaults.
    """
    return [
        path,
        mode_flag,
        start_flag,
        end_flag,
        "--operation",
        state.channel_tools_operation.get() or "mono_mean",
        "--width",
        state.channel_tools_width.get() or "100",
        "--source-channel",
        state.channel_tools_source_channel.get() or "left",
        "--invert",
        state.channel_tools_invert.get() or "both",
        ("--recursive" if state.channel_tools_recursive.get() else "--no-recursive"),
    ]


def _build_restoration_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    """Return the CLI argument list for the Restoration tool.

    Changed in 3.0.0: ``--mode`` and the de-crackle settings travel with the
    declip ones (F-M4 order #6).
    Changed in 3.6.0: ``--stages`` travels when the card names a chain (WP-3).

    The mode and both modes' settings travel together; the run applies the ones
    belonging to the chosen mode, so switching mode in the card never leaves a
    stale value behind (F-M4 order #6).
    """
    args = [
        path,
        mode_flag,
        start_flag,
        end_flag,
        "--mode",
        state.restore_mode.get(),
        "--threshold",
        state.restore_threshold.get(),
        "--max-run-ms",
        state.restore_max_run.get(),
        "--crackle-ratio",
        state.restore_crackle_ratio.get(),
        "--crackle-max-ms",
        state.restore_crackle_max_ms.get(),
        "--wow-drift-cents",
        state.restore_wow_drift.get(),
        # Changed in 3.0.0: the de-reverb's reverb time (F-M4 order #8).
        "--dereverb-rt60",
        state.restore_dereverb_rt60.get(),
        "--recursive" if state.restoration_recursive.get() else "--no-recursive",
    ]
    # Changed in 3.6.0: an optional ordered stage chain (WP-3).
    stages = state.restore_stages.get().strip()
    if stages:
        args.extend(["--stages", stages])
    return args


def _build_stem_separator_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    """Return the CLI argument list for the Stem Separator.

    A separation writes a whole output tree, so it cannot run without a
    destination; with no output folder (or no stem ticked) the builder returns
    an empty list and the card shows a required-field hint.  An empty list
    never emits a broken flag.  Four-stem models ignore the guitar and piano
    switches, and two-stem mode emits ``--two-stem`` instead of ``--stems``.
    """
    output = state.stem_separator_output_dir.get().strip()
    if not output:
        return BlockedArgs(
            "Stem output folder is required \u2014 choose a destination folder."
        )
    model = state.stem_separator_model.get()
    if state.stem_separator_two_stem.get():
        selection = ["--two-stem"]
    else:
        switches = {
            name: getattr(state, f"stem_separator_{name}").get()
            for name in SIX_STEM_NAMES
        }
        stems = list(selected_stems(switches, model))
        if not stems:
            return BlockedArgs("At least one stem must be ticked.")
        selection = ["--stems", ",".join(stems), "--no-two-stem"]
    args = [
        path,
        mode_flag,
        start_flag,
        end_flag,
        "--output-dir",
        output,
        "--model",
        model,
        *selection,
        "--format",
        state.stem_separator_format.get(),
        "--bit-depth",
        state.stem_separator_bit_depth.get(),
        "--sample-rate",
        state.stem_separator_sample_rate.get(),
        "--device",
        state.stem_separator_device.get(),
        "--mix" if state.stem_separator_mix.get() else "--no-mix",
        "--recursive" if state.stem_recursive.get() else "--no-recursive",
    ]
    return args


def _build_audio_joiner_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    """Return the Audio Joiner argv from the card's controls.

    The segment list is resolved against the folder, so the window opens in
    the order the card showed and a file name that contains a comma stays one
    segment.  Gap, crossfade and copy travel explicitly on every launch, so a
    saved preference never replaces the value the card shows.
    """
    args = [path, mode_flag, start_flag, end_flag]
    order = state.audio_joiner_order.get().strip()
    resolved = ",".join(available_order(path, order)) if order else ""
    args += ["--order", resolved]
    args += ["--output", state.audio_joiner_output.get().strip()]
    args += [
        "--gap-ms",
        state.audio_joiner_gap_ms.get().strip() or "0",
        "--crossfade-ms",
        state.audio_joiner_crossfade_ms.get().strip() or "0",
        "--copy" if state.audio_joiner_copy.get() else "--no-copy",
    ]
    return args


def _build_track_splitter_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    """Return the Track Splitter argv after checking its naming pattern."""
    from track_splitter.core.naming import pattern_error

    naming_error = pattern_error(state.track_splitter_naming.get())
    if naming_error:
        return BlockedArgs(naming_error)
    return (
        [path, mode_flag, start_flag, end_flag]
        + (
            ["--output-dir", state.track_splitter_output_dir.get()]
            if state.track_splitter_output_dir.get()
            else []
        )
        + [
            "--min-silence",
            state.track_splitter_min_silence.get() or "700",
            "--silence-db",
            state.track_splitter_silence_db.get() or "-45",
            "--min-track",
            state.track_splitter_min_track.get() or "5000",
            "--boundary",
            state.track_splitter_boundary.get() or "midpoint",
            # Changed in 3.4.0: the card's naming pattern reaches the run.
            "--naming",
            state.track_splitter_naming.get(),
        ]
        + ([] if state.track_splitter_cue.get() else ["--no-cue"])
    )


def _build_spectral_viewer_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    """Return the Spectral Viewer argv after checking its typed window fields."""
    from spectral_viewer.utils.cli_args import window_error

    window_problem = window_error(
        state.spectral_start_s.get() or "0",
        state.spectral_end_s.get() or "0",
        state.spectral_max_freq.get() or "0",
    )
    if window_problem:
        return BlockedArgs(window_problem)
    return [
        path,
        mode_flag,
        start_flag,
        end_flag,
        *(
            ["--output-dir", state.spectral_output_dir.get()]
            if state.spectral_output_dir.get()
            else []
        ),
        "--n-fft",
        state.spectral_n_fft.get(),
        "--db-range",
        state.spectral_db_range.get(),
        # Changed in 3.4.0: the card's colour map reaches the renderer.
        "--cmap",
        state.spectral_cmap.get(),
        # Changed in 3.4.0: the time window and the frequency ceiling travel
        # too, so the batch renders the slice the card shows.
        "--start-s",
        state.spectral_start_s.get() or "0",
        "--end-s",
        state.spectral_end_s.get() or "0",
        "--max-freq",
        state.spectral_max_freq.get() or "0",
    ]


def _build_waveform_editor_args(
    path: str,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
    state: AppState,
) -> list[str]:
    """Return the Waveform Editor argv after checking its shared rules."""
    from waveform_editor.core import parameters as waveform_parameters
    from waveform_editor.utils.cli_args import options_error

    edits = state.waveform_edits.get().strip()
    output_dir = state.waveform_output_dir.get().strip()
    output_format = state.waveform_format.get().strip() or str(
        waveform_parameters.OUTPUT_FORMAT.default
    )
    in_place = bool(state.waveform_in_place.get())
    problem = options_error(edits, output_dir, output_format, in_place)
    if problem:
        return BlockedArgs(problem)
    return [
        path,
        mode_flag,
        start_flag,
        end_flag,
        "--edit",
        edits,
        "--output-dir",
        output_dir,
        "--format",
        output_format,
        "--in-place" if in_place else "--no-in-place",
    ]


def _build_cd_ripper_args(
    state: AppState,
    mode_flag: str,
    start_flag: str,
    end_flag: str,
) -> list[str]:
    """Return the CLI argument list for the CD Ripper.

    The CD Ripper has no positional folder — its destination is
    ``--output-dir`` — so the shared run-mode/start/end tokens lead the list.
    """
    args: list[str] = [mode_flag, start_flag, end_flag]
    output_dir = state.cd_ripper_output_dir.get()
    if output_dir:
        args += ["--output-dir", output_dir]
    args += ["--format", state.cd_ripper_format.get()]
    # Changed in 3.4.0: the card's quality slider reaches the ripper, so a
    # level picked in the driver is not replaced by the format's default.
    quality = state.cd_ripper_quality.get()
    if quality:
        args += ["--quality", quality]
    # Changed in 3.4.0: the card's Verify Rips row reaches the ripper the same
    # way the standalone window's setting does.
    verify = state.cd_ripper_verify.get()
    if verify:
        args += ["--verify", verify]
    # Changed in 3.8.0: the low-level read mode, paranoid attempt count and
    # test-and-copy option reach the ripper the same way the window's do.
    read_mode = state.cd_ripper_read_mode.get()
    if read_mode:
        args += ["--read-mode", read_mode]
    read_attempts = state.cd_ripper_read_attempts.get()
    if read_attempts:
        args += ["--read-attempts", read_attempts]
    if state.cd_ripper_test_and_copy.get():
        args.append("--test-and-copy")
    tracks = state.cd_ripper_tracks.get()
    if tracks:
        args += ["--tracks", tracks]
    if state.cd_ripper_cue.get():
        args.append("--cue")
    args += _driver_display_flags(state.util_clear_logs_var, state.parallel_var)
    return args


def get_fingerprinter_api_key_env(state: AppState) -> dict[str, dict[str, str]]:
    """Return the AcoustID API key as a tool_id→env-var mapping.

    The API key is passed to the fingerprinter subprocess via the
    ``ACOUSTID_API_KEY`` environment variable rather than a ``--api-key``
    command-line argument, so it is not exposed to local process listing
    (``GetCommandLine``).  The fingerprinter CLI resolves
    ``ACOUSTID_API_KEY`` via ``load_api_key()`` before falling back to
    the stored config value.
    """
    key = state.fingerprinter_api_key.get()
    if key:
        return {"fingerprinter": {"ACOUSTID_API_KEY": key}}
    return {}
