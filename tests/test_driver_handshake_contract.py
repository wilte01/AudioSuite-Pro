"""
Lock: one driver handshake, proven against each tool's real parser.

Changed in 4.1.0: Genre Sync joins the driven table, its scope round-trips
with its given flag, and the table holds 33 tools (25 driven, 8 exceptions)
(W3-10).
Changed in 4.1.0: Tempo Analyzer joins the driven table, its scheme and scope
round-trip with given flags, and the table holds 33 tools (24 driven, 9
exceptions) (W3-9).
Changed in 4.1.0: Lyrics Manager joins the driven table, its seven card options
round-trip with given flags, and the table holds 33 tools (23 driven, 10
exceptions) (W3-8).
Changed in 4.1.0: Mood Analyzer joins the driven table, its four card options
round-trip with given flags, and the table holds 33 tools (22 driven, 11
exceptions) (W3-7).
Changed in 4.1.0: Key Detector joins the driven table, its four card options
round-trip with given flags, and the table holds 33 tools (21 driven, 12
exceptions) (W3-6).
Changed in 4.1.0: BPM Analyzer joins the driven table and its card options
round-trip with their given flags (W3-5).
Changed in 4.1.0: W4-8 adds the Duplicate Finder card-options round trip and
moves the sample threshold into the shared 0.02-0.40 band.
Changed in 4.1.0: the Spectral Viewer card's seven options round-trip with
their given flags (W4-7).
Changed in 4.1.0: the Pitch / Time card's mode and value round-trip through
the shared parser with their given flags (W4-12).
Changed in 4.1.0: the ASX Playlist Extractor card's scope round-trips through
the real builder and parser with its given flag (W4-14).

Changed in 3.0.0: the Restoration state carries ``--mode`` and the de-crackle
settings, so the builder's argv and the tool's parser are proven to agree on
them too (F-M4 order #6).

Changed in 3.2.0: the retired mood batch tagger leaves the table (REC-5).

The audit (C-M8) found the handshake read four different ways: four tools each
carried a ``_scan_value_options``, four carried their own
``looks_like_driver_argv``, ``album_art_sync`` had ``_flag_value``, and nothing
checked that the argv ``master_driver.runner.arg_builder`` emits is the argv a
tool can read. A tool whose parser drifted simply ignored the driver's mode.

This file holds the contract:

1. ``HANDSHAKE_TOOLS`` covers the first-party registry exactly, so a new tool
   cannot join the suite without declaring how it reads the handshake (or why
   it is not driven here).
2. The nine tools this item moved onto the shared grammar are driven with the
   **real builder's** argv — the state below stands in for ``AppState``, the
   builder is the shipped one — and each one's **real** ``parse()`` must report
   the same reading the shared grammar takes from that argv. Agreeing with the
   grammar is the contract; reading it *differently* is the drift being closed.
3. Every launched tool is told the driver's mode and its auto-start/auto-end
   pair, so no builder can silently drop the handshake (finding F-WP4-1,
   fixed in decision D-30). The ASX Extractor is the one named exception:
   its argv carries the mode as the label its own dropdown displays, so a
   shared-mode token there would be a second source nothing reads.
4. Two real ``.pyw`` launchers are executed with a handshake argv and must
   reach window construction.

Changed in 2.4.1: new contract over the shared driver grammar (plan WP-4).
Changed in 3.8.0: the handshake state carries rg_tag_mode (WP-11).
Changed in 4.1.0: the handshake state carries rg_apply_gain so the ReplayGain
Analyzer entry emits its lossless MP3 gain pair, and ReplayGain Analyzer joins
the driven table so the real builder argv and parser are locked together
(W3-2).
Changed in 4.1.0: Album Genre Tagger joins the driven table, and its coverage
and scope options round-trip through the real builder and parser (W3-3).
Changed in 4.1.0: Album Art Sync's five card settings round-trip through the
real builder and parser, with every given flag set (W3-4).
Changed in 2.5.0: the handshake table gains the Track Splitter (F-E4).
Changed in 2.6.0: the table gains the CUE Sheet Generator as a driven tool.
Its window fronts the shared `cue generate` builder, and its arg-builder entry
is the four-flag grammar its own `parse()` reads, so the batch can schedule it
(F-E8, D-19).  The Driver-state double answers `duplicate_exact_mode` as well,
because the Duplicate Finder builder now emits `--exact` and its parser
validates the value (F-E9).
Changed in 2.7.0: ``pitch_time`` is declared and driven (F-S4).

Changed in 2.8.0: the handshake table and its exception count follow 32 tools.
Changed in 3.6.0: the Waveform Editor joins as a driven tool (WP-1).
"""

from __future__ import annotations

import importlib
import sys
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from audio_suite_shared.cli_helpers import (
    DRIVER_MODE_TOKENS,
    parse_driver_handshake,
    scan_value_options,
)
from audio_suite_shared.tool_plugin import get_registry
from master_driver.runner import arg_builder

REPO_ROOT = Path(__file__).resolve().parents[1]


class _Var:
    """Stand-in for a ``tk.StringVar``/``BooleanVar`` the builder reads."""

    def __init__(self, value: Any) -> None:
        self._value = value

    def get(self) -> Any:
        return self._value


class _Toggles:
    """``state.module_toggles`` stand-in: every module is switched on."""

    def __getitem__(self, key: str) -> _Var:
        return _Var(True)


class _DriverState:
    """The ``AppState`` surface ``arg_builder`` reads, with known values.

    Everything the builder asks for resolves to a string, which is what makes
    the emitted argv a real argv rather than a list of mocks. The overrides are
    the values a tool's own parser validates, so a failure here means the
    builder and the parser disagree rather than that a value was malformed.
    """

    #: Values a driven tool's parser validates, or which a falsy "" suppresses.
    OVERRIDES: dict[str, Any] = {
        "converter_output_format": "mp3",
        "converter_quality": "0",
        "converter_target_lufs": "-16",
        "converter_sample_rate": "",
        "converter_bit_depth": "",
        "converter_bitrate_kbps": "",
        "converter_rate_mode": "auto",
        "converter_resampler": "soxr",
        "converter_copy_stream": False,
        "converter_overwrite": "replace",
        "art_res": "800",
        "art_min_dim": "500",
        "art_match_threshold": "0.85",
        "bpm_range_min": "60",
        "bpm_range_max": "200",
        "bpm_duration": "45",
        "bpm_parallel": False,
        "bpm_workers": "2",
        "bpm_recursive": True,
        "key_duration": "90",
        "key_parallel": False,
        "key_workers": "2",
        "key_recursive": True,
        "mood_duration": "90",
        "mood_parallel": False,
        "mood_workers": "2",
        "mood_recursive": True,
        "lyrics_provider": "sidecar",
        "lyrics_request_timeout": "30",
        "lyrics_skip_existing": False,
        "lyrics_plain_fallback": False,
        "lyrics_parallel": True,
        "lyrics_workers": "2",
        "lyrics_recursive": True,
        "rg_lufs": "-16.0",
        "rg_tag_mode": "auto",
        "album_genre_coverage": "50",
        "rg_apply_gain": False,
        "tempo_scheme": "Italian",
        "duplicate_threshold": "0.25",
        "duplicate_exact_mode": "off",
        "dup_disposition": "quarantine",
        "duplicate_disposition": "quarantine",
        "file_reorg_action": "copy",
        "restore_mode": "decrackle",
        "restore_stages": "",
        "restore_threshold": "0.9",
        "restore_max_run": "3",
        "restore_crackle_ratio": "5.0",
        "restore_crackle_max_ms": "3.0",
        "restore_wow_drift": "4.0",
        "restore_dereverb_rt60": "0.8",
        "track_splitter_min_silence": "700",
        "track_splitter_silence_db": "-45",
        "track_splitter_min_track": "5000",
        "track_splitter_boundary": "midpoint",
        "track_splitter_cue": True,
        "audio_joiner_order": "",
        "audio_joiner_output": "",
        "audio_joiner_gap_ms": "0",
        "audio_joiner_crossfade_ms": "0",
        "audio_joiner_copy": True,
        "channel_tools_operation": "mono_minus3db",
        "channel_tools_width": "150",
        "channel_tools_source_channel": "right",
        "channel_tools_invert": "both",
        "library_stats_incremental": "Incremental Scan",
        "library_stats_camelot": False,
        "spectral_output_dir": "",
        "spectral_cmap": "magma",
        "spectral_db_range": "80",
        "spectral_n_fft": "2048",
        "spectral_start_s": "0",
        "spectral_end_s": "0",
        "spectral_max_freq": "0",
        # Changed in 3.4.0: the selection the card now sends.  The generic "1"
        # gives an end equal to the start, which the parser refuses.
        "spectral_repair_start": "0",
        "spectral_repair_end": "0",
        "spectral_repair_method": "interpolate",
        # Changed in 3.6.0: the Waveform Editor's saved edit script and output
        # options; a blank script would block the step (WP-1).
        "waveform_edits": "gain:-1",
        "waveform_output_dir": "",
        "waveform_format": "auto",
        "waveform_in_place": False,
        "track_splitter_naming": "{track:02d} - {title}",
        "cue_sheet_output": "",
        "cue_sheet_album_title": "",
        "cue_sheet_album_artist": "",
        # Changed in 4.1.0: Pitch / Time's shared card settings (W4-12).
        "pitch_time_mode": "tempo",
        "pitch_time_rate": "1.25",
        "pitch_time_semitones": "-2",
        "tag_field_updater_filename_mode": False,
        "tag_field_updater_patterns": "",
        "tag_field_updater_action_group": "",
        "tag_field_updater_only_fill_blanks": True,
        "tag_field_updater_rule_template": "",
        "library_stats_export_csv": "",
        "library_stats_export_json": "",
        "library_stats_export_m3u": "",
        "library_stats_export_html": "",
        # Changed in 3.0.0: a band repair the command's parser accepts (F-M2
        # order #5); the generic "1" is not a band.
        "spectral_repair_op": "attenuate",
        "spectral_repair_band": "900-1100",
        "spectral_repair_db": "-12",
        "parallel_var": False,
        "util_parallel_var": False,
        "clear_logs_var": True,
        "util_clear_logs_var": True,
    }

    def __init__(self, directory: Path) -> None:
        self._directory = directory
        self.dir_path = _Var(str(directory))
        self.refinery_source = _Var(str(directory))
        self.refinery_output = _Var("")
        self.global_mode = _Var("Live Update")
        self.util_global_mode = _Var("Live Update")
        self.auto_start = _Var(True)
        self.auto_end = _Var(True)
        self.util_auto_start = _Var(True)
        self.util_auto_end = _Var(True)
        self.module_toggles = _Toggles()

    def __getattr__(self, name: str) -> _Var:
        if name in self.OVERRIDES:
            return _Var(self.OVERRIDES[name])
        # A destination folder the parser validates: point it at the driver's
        # folder, which exists, rather than at a placeholder.
        if "output_dir" in name:
            return _Var(str(self._directory))
        # Numeric settings the driven tools validate against a range; the
        # spelling differs per tool, so resolve by what the name is about.
        if "fft" in name:
            return _Var("2048")
        if "threshold" in name:
            return _Var("0.9")
        if "db_range" in name or "colour_range" in name:
            return _Var("80")
        return _Var("1")


@dataclass(frozen=True)
class ToolSpec:
    """How one tool reads the handshake, or why it is not driven here.

    Attributes:
        parse_module: Importable module holding the tool's ``parse()``.
        path_attribute: The attribute the parsed path lands in.
        reason: Why the tool is not driven by this contract. Empty means it is
            driven.
    """

    parse_module: str = ""
    path_attribute: str = "folder_path"
    reason: str = ""


#: Why a tool that reads the handshake is not driven here: WP-4 changed the
#: nine below and left the membership parsers to their own suites.
_UNCHANGED = (
    "reads the handshake with apply_handshake_membership, which this item did "
    "not touch; its own test_cli_args.py locks the reading"
)

#: Every first-party manifest, and how its handshake is read. The registry
#: comparison below is exact: a new tool fails here until it is declared.
HANDSHAKE_TOOLS: dict[str, ToolSpec] = {
    "scrubber": ToolSpec(reason=_UNCHANGED),
    "fingerprinter": ToolSpec(reason=_UNCHANGED),
    "replaygain": ToolSpec("replaygain_analyzer.utils.cli_args"),
    "album_genre": ToolSpec("album_genre_tagger.utils.cli_args"),
    "genre_sync": ToolSpec("genre_sync.utils.cli_args"),
    "bpm": ToolSpec("bpm_analyzer.utils.cli_args"),
    "tempo": ToolSpec("tempo_analyzer.utils.cli_args"),
    "key": ToolSpec("key_detector.utils.cli_args"),
    "mood_analyzer": ToolSpec("mood_analyzer.utils.cli_args"),
    "art": ToolSpec("album_art_sync.utils.cli_args"),
    "lyrics_manager": ToolSpec("lyrics_manager.utils.cli_args"),
    "converter": ToolSpec(reason=_UNCHANGED),
    "pitch_time": ToolSpec("pitch_time.utils.cli_args"),
    "cue_sheet": ToolSpec("cue_sheet.utils.cli_args"),
    # Changed in 2.6.0: the Artwork Extractor is driven with the four-flag
    # handshake plus its own sidecar options (F-E10 follow-up).
    "artwork": ToolSpec("artwork_extractor.utils.cli_args"),
    "asx_extractor": ToolSpec(
        reason=(
            "parses through argparse and conveys the mode as the label for "
            "its own --mode dropdown, which its window displays, instead of "
            "the shared --live/--dry token; a second token would be a source "
            "nothing reads. Its own test_cli_args.py locks the parse"
        )
    ),
    "album_art_normalizer": ToolSpec(reason=_UNCHANGED),
    "library_stats": ToolSpec("library_stats.utils.cli_args"),
    "spectral_viewer": ToolSpec("spectral_viewer.utils.cli_args"),
    # Changed in 3.6.0: the waveform editor's launcher parser (WP-1).
    "waveform_editor": ToolSpec("waveform_editor.utils.cli_args"),
    # Changed in 3.0.0: the spectral repair editor's batch command (F-M2 order
    # #5) is driven with the shared four-flag handshake.
    "spectral_repair": ToolSpec("spectral_repair.utils.cli_args"),
    "file_reorganizer": ToolSpec("file_reorganizer.utils.cli_args"),
    "tag_field_updater": ToolSpec("tag_field_updater.utils.cli_args"),
    "tag_editor": ToolSpec("tag_editor.utils.cli_args"),
    "duplicate_finder": ToolSpec("duplicate_finder.utils.cli_args"),
    "restoration": ToolSpec("restoration.utils.cli_args"),
    "track_splitter": ToolSpec("track_splitter.utils.cli_args"),
    "audio_joiner": ToolSpec("audio_joiner.utils.cli_args"),
    "channel_tools": ToolSpec("channel_tools.utils.cli_args"),
    "cd_ripper": ToolSpec("cd_ripper.utils.cli_args", path_attribute="output_dir"),
    "stem_separator": ToolSpec(
        reason=(
            "its builder returns an empty argv until an output folder and a "
            "stem are chosen, which the driver reports as 'cannot run as "
            "configured' — there is no handshake to read"
        )
    ),
    "audio_refinery": ToolSpec(
        reason=(
            "its argv is the Refine tab's own grammar (--source, --auto-start, "
            "--auto-end), not the shared --start/--end spelling; WP-4 leaves "
            "that spelling alone rather than silently redefining it"
        )
    ),
    "undo_tag_edits": ToolSpec(
        reason=(
            "opens the undo window with no argv contract; its launcher parses "
            "nothing, so there is no handshake to read"
        )
    ),
}

#: The tools this item moved onto the shared grammar.
DRIVEN_TOOLS: tuple[str, ...] = tuple(
    tool_id for tool_id, spec in HANDSHAKE_TOOLS.items() if not spec.reason
)

#: Tools the driver launches with no shared mode flag. The ASX Extractor
#: carries the mode as its dropdown label instead (D-30 names why).
NO_MODE_IN_ARGV: tuple[str, ...] = ("asx_extractor",)


def _builder_argv(directory: Path) -> dict[str, list[str]]:
    """Return each tool's driver argv, built by the shipped builder.

    Args:
        directory: The folder the driver is pointed at.

    Returns:
        Mapping of tool id to the argv ``arg_builder`` emits for it.
    """
    state = _DriverState(directory)
    built: dict[str, list[str]] = {}
    for specs in (
        arg_builder.build_enrich_args(state),
        arg_builder.build_utility_args(state),
    ):
        for _toggle, manifest, argv in specs:
            built[manifest.id] = list(argv)
    return built


class TestTheTableCoversTheRegistry:
    def test_every_first_party_tool_is_declared(self) -> None:
        declared = set(HANDSHAKE_TOOLS)
        registry = {manifest.id for manifest in get_registry().first_party}
        assert declared == registry, (
            f"undeclared: {sorted(registry - declared)}; "
            f"stale: {sorted(declared - registry)}"
        )

    def test_the_table_is_not_empty_and_records_its_exceptions(self) -> None:
        # Changed in 4.1.0: Genre Sync joins the driven table (W3-10), so
        # the table holds 33, 25 are driven and the exceptions 8.
        assert len(HANDSHAKE_TOOLS) == 33
        assert len(DRIVEN_TOOLS) == 25, DRIVEN_TOOLS
        excluded = {t for t, spec in HANDSHAKE_TOOLS.items() if spec.reason}
        assert len(excluded) == 8


class TestTheParserAgreesWithTheGrammar:
    @pytest.mark.parametrize("tool_id", DRIVEN_TOOLS)
    def test_the_real_parser_reads_the_real_builder_argv(
        self, tool_id: str, tmp_path: Path
    ) -> None:
        argv = _builder_argv(tmp_path)[tool_id]
        assert argv, f"{tool_id}: the builder emitted nothing to parse"

        # The driver launches ``[python, <launcher>.pyw, *argv]`` and each tool
        # parses ``sys.argv``, so the program name sits at index 0.
        launched = [f"{tool_id}.pyw", *argv]
        reading = parse_driver_handshake(launched)
        spec = HANDSHAKE_TOOLS[tool_id]
        module = importlib.import_module(spec.parse_module)
        args = module.parse(launched)

        assert getattr(args, spec.path_attribute) == str(tmp_path), (
            f"{tool_id}: {spec.path_attribute} did not survive the round trip"
        )
        assert args.live_mode is reading.live_mode, f"{tool_id}: mode differs"
        assert args.auto_start is reading.auto_start, f"{tool_id}: auto-start"
        assert args.auto_end is reading.auto_end, f"{tool_id}: auto-end"
        assert args.clear_logs is bool(reading.clear_logs), f"{tool_id}: logs"

    def test_replaygain_card_options_survive_the_driver_argv(
        self, tmp_path: Path
    ) -> None:
        """W3-2: the card's four settings and display mirrors round-trip."""
        import replaygain_analyzer.utils.cli_args as replaygain_cli

        state = _DriverState(tmp_path)
        state.rg_lufs = _Var("-23.0")
        state.rg_recursive = _Var(True)
        state.rg_tag_mode = _Var("r128")
        state.rg_apply_gain = _Var(True)
        state.clear_logs_var = _Var(True)
        state.parallel_var = _Var(True)
        argv = next(
            args
            for _toggle, manifest, args in arg_builder.build_enrich_args(state)
            if manifest.id == "replaygain"
        )

        parsed = replaygain_cli.parse(["ReplayGain_Analyzer.pyw", *argv])

        assert parsed.target_lufs == -23.0
        assert parsed.recursive is True
        assert parsed.tag_mode == "r128"
        assert parsed.apply_lossless_gain is True
        assert parsed.target_lufs_given is True
        assert parsed.recursive_given is True
        assert parsed.tag_mode_given is True
        assert parsed.apply_lossless_gain_given is True
        assert parsed.live_mode is True
        assert parsed.auto_start is True
        assert parsed.auto_end is True
        assert parsed.clear_logs is True
        assert parsed.parallel_run is True

    def test_album_genre_card_options_survive_the_driver_argv(
        self, tmp_path: Path
    ) -> None:
        """W3-3: the card's coverage and scope round-trip with the mirrors."""
        import album_genre_tagger.utils.cli_args as album_genre_cli

        state = _DriverState(tmp_path)
        state.album_genre_coverage = _Var("75")
        state.album_genre_recursive = _Var(True)
        state.clear_logs_var = _Var(True)
        state.parallel_var = _Var(True)
        argv = next(
            args
            for _toggle, manifest, args in arg_builder.build_enrich_args(state)
            if manifest.id == "album_genre"
        )

        parsed = album_genre_cli.parse(["Album_Genre_Tagger.pyw", *argv])

        assert parsed.min_coverage == 75
        assert parsed.recursive is True
        assert parsed.min_coverage_given is True
        assert parsed.recursive_given is True
        assert parsed.live_mode is True
        assert parsed.auto_start is True
        assert parsed.auto_end is True
        assert parsed.clear_logs is True
        assert parsed.parallel_run is True

    def test_album_art_sync_card_options_survive_the_driver_argv(
        self, tmp_path: Path
    ) -> None:
        """W3-4: the card's five settings round-trip with their given flags."""
        import album_art_sync.utils.cli_args as album_art_cli

        state = _DriverState(tmp_path)
        state.art_res = _Var("1200")
        state.art_purge = _Var(False)
        state.art_min_dim = _Var("800")
        state.art_match_threshold = _Var("0.90")
        state.art_sync_recursive = _Var(True)
        state.clear_logs_var = _Var(True)
        state.parallel_var = _Var(True)
        argv = next(
            args
            for _toggle, manifest, args in arg_builder.build_enrich_args(state)
            if manifest.id == "art"
        )

        parsed = album_art_cli.parse(["Album_Art_Synch.pyw", *argv])

        assert parsed.embed_size == "1200"
        assert parsed.purge is False
        assert parsed.min_art_dimension == 800
        assert parsed.album_match_threshold == 0.90
        assert parsed.recursive is True
        assert parsed.embed_size_given is True
        assert parsed.purge_given is True
        assert parsed.min_art_dimension_given is True
        assert parsed.album_match_threshold_given is True
        assert parsed.recursive_given is True
        assert parsed.live_mode is True
        assert parsed.auto_start is True
        assert parsed.auto_end is True
        assert parsed.clear_logs is True
        assert parsed.parallel_run is True

    def test_album_art_sync_accepts_non_stop_valid_values(self, tmp_path: Path) -> None:
        """W3-4: valid handshake values between or beyond slider stops survive."""
        import album_art_sync.utils.cli_args as album_art_cli

        cases = ((750, 0.88), (200, 0.01), (2000, 1.0))
        for min_dim, threshold in cases:
            parsed = album_art_cli.parse(
                [
                    "Album_Art_Synch.pyw",
                    str(tmp_path),
                    "--min-dimension",
                    str(min_dim),
                    "--match-threshold",
                    str(threshold),
                ]
            )
            assert parsed.min_art_dimension == min_dim
            assert parsed.album_match_threshold == threshold
            assert parsed.min_art_dimension_given is True
            assert parsed.album_match_threshold_given is True

    def test_bpm_card_options_survive_the_driver_argv(self, tmp_path: Path) -> None:
        """W3-5: the card's six settings round-trip with their given flags."""
        import bpm_analyzer.utils.cli_args as bpm_cli

        state = _DriverState(tmp_path)
        state.bpm_range_min = _Var("60")
        state.bpm_range_max = _Var("200")
        state.bpm_duration = _Var("45")
        state.bpm_parallel = _Var(True)
        state.bpm_workers = _Var("6")
        state.bpm_recursive = _Var(True)
        state.clear_logs_var = _Var(True)
        state.parallel_var = _Var(True)
        argv = next(
            args
            for _toggle, manifest, args in arg_builder.build_enrich_args(state)
            if manifest.id == "bpm"
        )

        parsed = bpm_cli.parse(["BPM_Analyzer.pyw", *argv])

        assert parsed.bpm_min == 60
        assert parsed.bpm_max == 200
        assert parsed.duration == 45
        assert parsed.parallel_mode is True
        assert parsed.max_workers == 6
        assert parsed.recursive is True
        assert parsed.bpm_min_given is True
        assert parsed.bpm_max_given is True
        assert parsed.duration_given is True
        assert parsed.parallel_mode_given is True
        assert parsed.max_workers_given is True
        assert parsed.recursive_given is True
        assert parsed.live_mode is True
        assert parsed.auto_start is True
        assert parsed.auto_end is True
        assert parsed.clear_logs is True
        assert parsed.parallel_run is True

    def test_key_card_options_survive_the_driver_argv(self, tmp_path: Path) -> None:
        """W3-6: the card's four settings round-trip with their given flags."""
        import key_detector.utils.cli_args as key_cli

        state = _DriverState(tmp_path)
        state.key_duration = _Var("120")
        state.key_parallel = _Var(True)
        state.key_workers = _Var("6")
        state.key_recursive = _Var(False)
        state.clear_logs_var = _Var(True)
        state.parallel_var = _Var(True)
        argv = next(
            args
            for _toggle, manifest, args in arg_builder.build_enrich_args(state)
            if manifest.id == "key"
        )

        parsed = key_cli.parse(["Key_Detector.pyw", *argv])

        assert parsed.analysis_duration == 120
        assert parsed.parallel_mode is True
        assert parsed.max_workers == 6
        assert parsed.recursive is False
        assert parsed.duration_given is True
        assert parsed.parallel_mode_given is True
        assert parsed.max_workers_given is True
        assert parsed.recursive_given is True
        assert parsed.live_mode is True
        assert parsed.auto_start is True
        assert parsed.auto_end is True
        assert parsed.clear_logs is True
        assert parsed.parallel_run is True

    def test_mood_card_options_survive_the_driver_argv(self, tmp_path: Path) -> None:
        """W3-7: the card's four settings round-trip with their given flags."""
        import mood_analyzer.utils.cli_args as mood_cli

        state = _DriverState(tmp_path)
        state.mood_duration = _Var("120")
        state.mood_parallel = _Var(True)
        state.mood_workers = _Var("6")
        state.mood_recursive = _Var(False)
        state.clear_logs_var = _Var(True)
        state.parallel_var = _Var(True)
        argv = next(
            args
            for _toggle, manifest, args in arg_builder.build_enrich_args(state)
            if manifest.id == "mood_analyzer"
        )

        parsed = mood_cli.parse(["Mood_Analyzer.pyw", *argv])

        assert parsed.analysis_duration == 120
        assert parsed.parallel_mode is True
        assert parsed.max_workers == 6
        assert parsed.recursive is False
        assert parsed.duration_given is True
        assert parsed.parallel_mode_given is True
        assert parsed.max_workers_given is True
        assert parsed.recursive_given is True
        assert parsed.live_mode is True
        assert parsed.auto_start is True
        assert parsed.auto_end is True
        assert parsed.clear_logs is True
        assert parsed.parallel_run is True

    def test_lyrics_card_options_survive_the_driver_argv(self, tmp_path: Path) -> None:
        """W3-8: the card's seven settings round-trip with their given flags."""
        import lyrics_manager.utils.cli_args as lyrics_cli

        state = _DriverState(tmp_path)
        state.lyrics_provider = _Var("sidecar")
        state.lyrics_request_timeout = _Var("30")
        state.lyrics_skip_existing = _Var(False)
        state.lyrics_plain_fallback = _Var(False)
        state.lyrics_parallel = _Var(True)
        state.lyrics_workers = _Var("6")
        state.lyrics_recursive = _Var(False)
        state.clear_logs_var = _Var(True)
        state.parallel_var = _Var(True)
        argv = next(
            args
            for _toggle, manifest, args in arg_builder.build_enrich_args(state)
            if manifest.id == "lyrics_manager"
        )

        parsed = lyrics_cli.parse(["Lyrics_Manager.pyw", *argv])

        assert parsed.provider == "sidecar"
        assert parsed.request_timeout == 30.0
        assert parsed.skip_existing is False
        assert parsed.plain_fallback is False
        assert parsed.parallel_mode is True
        assert parsed.max_workers == 6
        assert parsed.recursive is False
        assert parsed.provider_given is True
        assert parsed.request_timeout_given is True
        assert parsed.skip_existing_given is True
        assert parsed.plain_fallback_given is True
        assert parsed.parallel_mode_given is True
        assert parsed.max_workers_given is True
        assert parsed.recursive_given is True
        assert parsed.mode_given is True
        assert parsed.live_mode is True
        assert parsed.auto_start is True
        assert parsed.auto_end is True
        assert parsed.clear_logs is True
        assert parsed.parallel_run is True

    def test_tempo_card_options_survive_the_driver_argv(self, tmp_path: Path) -> None:
        """W3-9: the card's scheme and scope round-trip with their given flags."""
        import tempo_analyzer.utils.cli_args as tempo_cli

        state = _DriverState(tmp_path)
        state.tempo_scheme = _Var("English")
        state.tempo_recursive = _Var(True)
        state.clear_logs_var = _Var(True)
        state.parallel_var = _Var(True)
        argv = next(
            args
            for _toggle, manifest, args in arg_builder.build_enrich_args(state)
            if manifest.id == "tempo"
        )

        parsed = tempo_cli.parse(["Tempo_Analyzer.pyw", *argv])

        assert parsed.scheme == "English"
        assert parsed.recursive is True
        assert parsed.scheme_given is True
        assert parsed.recursive_given is True
        assert parsed.mode_given is True
        assert parsed.live_mode is True
        assert parsed.auto_start is True
        assert parsed.auto_end is True
        assert parsed.clear_logs is True
        assert parsed.parallel_run is True

    def test_genre_sync_card_options_survive_the_driver_argv(
        self, tmp_path: Path
    ) -> None:
        """W3-10: the card's scope round-trips with its given flag."""
        import genre_sync.utils.cli_args as genre_cli

        state = _DriverState(tmp_path)
        state.genre_sync_recursive = _Var(True)
        state.clear_logs_var = _Var(True)
        state.parallel_var = _Var(True)
        argv = next(
            args
            for _toggle, manifest, args in arg_builder.build_enrich_args(state)
            if manifest.id == "genre_sync"
        )

        parsed = genre_cli.parse(["Genre_Sync.pyw", *argv])

        assert parsed.recursive is True
        assert parsed.recursive_given is True
        assert parsed.mode_given is True
        assert parsed.live_mode is True
        assert parsed.auto_start is True
        assert parsed.auto_end is True
        assert parsed.clear_logs is True
        assert parsed.parallel_run is True

    def test_asx_card_options_survive_the_driver_argv(self, tmp_path: Path) -> None:
        """W4-14: the card's scope round-trips with its given flag."""
        import asx_extractor.utils.cli_args as asx_cli

        state = _DriverState(tmp_path)
        state.asx_recursive = _Var(False)
        argv = next(
            args
            for _toggle, manifest, args in arg_builder.build_utility_args(state)
            if manifest.id == "asx_extractor"
        )

        parsed = asx_cli.parse(list(argv))

        assert parsed.recursive is False
        assert parsed.recursive_given is True
        assert parsed.mode == "Execute Extraction (Permanent)"

        omitted = asx_cli.parse([str(tmp_path)])
        assert omitted.recursive_given is False

    def test_spectral_viewer_card_options_survive_the_driver_argv(
        self, tmp_path: Path
    ) -> None:
        """W4-7: the card's seven settings round-trip with their given flags."""
        import spectral_viewer.utils.cli_args as spectral_cli

        state = _DriverState(tmp_path)
        state.spectral_output_dir = _Var(str(tmp_path / "images"))
        state.spectral_start_s = _Var("0.5")
        state.spectral_end_s = _Var("2.5")
        state.spectral_max_freq = _Var("4000")
        state.spectral_db_range = _Var("60")
        state.spectral_n_fft = _Var("4096")
        state.spectral_cmap = _Var("viridis")
        state.clear_logs_var = _Var(True)
        state.parallel_var = _Var(True)
        argv = next(
            args
            for specs in (
                arg_builder.build_enrich_args(state),
                arg_builder.build_utility_args(state),
            )
            for _toggle, manifest, args in specs
            if manifest.id == "spectral_viewer"
        )

        parsed = spectral_cli.parse(["Spectral_Viewer.pyw", *argv])

        assert parsed.output_dir == str(tmp_path / "images")
        assert parsed.start_s == pytest.approx(0.5)
        assert parsed.end_s == pytest.approx(2.5)
        assert parsed.max_freq == pytest.approx(4000.0)
        assert parsed.db_range == pytest.approx(60.0)
        assert parsed.n_fft == 4096
        assert parsed.cmap == "viridis"
        assert parsed.output_dir_given is True
        assert parsed.start_s_given is True
        assert parsed.end_s_given is True
        assert parsed.max_freq_given is True
        assert parsed.db_range_given is True
        assert parsed.n_fft_given is True
        assert parsed.cmap_given is True
        assert parsed.live_mode is True
        assert parsed.auto_start is True
        assert parsed.auto_end is True
        assert parsed.clear_logs is True
        assert parsed.parallel_run is True

    def test_pitch_time_card_options_survive_the_driver_argv(
        self, tmp_path: Path
    ) -> None:
        """W4-12: the card's mode and value round-trip with their given flags."""
        import pitch_time.utils.cli_args as pitch_cli

        state = _DriverState(tmp_path)
        state.pitch_time_mode = _Var("pitch")
        state.pitch_time_rate = _Var("1.25")
        state.pitch_time_semitones = _Var("-2.5")
        state.util_clear_logs_var = _Var(True)
        state.parallel_var = _Var(True)
        argv = next(
            args
            for specs in (
                arg_builder.build_enrich_args(state),
                arg_builder.build_utility_args(state),
            )
            for _toggle, manifest, args in specs
            if manifest.id == "pitch_time"
        )

        parsed = pitch_cli.parse(["Pitch_Time.pyw", *argv])

        assert parsed.folder_path == str(tmp_path)
        assert parsed.semitones == "-2.5"
        assert parsed.semitones_given is True
        assert parsed.rate_given is False
        assert parsed.live_mode is True
        assert parsed.run_mode_given is True
        assert parsed.auto_start is True
        assert parsed.auto_end is True
        assert parsed.clear_logs is True
        assert parsed.parallel_run is True

    def test_duplicate_finder_card_options_survive_the_driver_argv(
        self, tmp_path: Path
    ) -> None:
        """W4-8: the card's four settings round-trip with their given flags."""
        import duplicate_finder.utils.cli_args as duplicate_cli

        state = _DriverState(tmp_path)
        state.duplicate_exact_mode = _Var("also")
        state.duplicate_threshold = _Var("0.25")
        state.duplicate_disposition = _Var("delete")
        state.duplicate_quarantine_dir = _Var(str(tmp_path / "quarantine"))
        state.clear_logs_var = _Var(True)
        state.parallel_var = _Var(True)
        argv = next(
            args
            for specs in (
                arg_builder.build_enrich_args(state),
                arg_builder.build_utility_args(state),
            )
            for _toggle, manifest, args in specs
            if manifest.id == "duplicate_finder"
        )

        parsed = duplicate_cli.parse(["Duplicate_Finder.pyw", *argv])

        assert parsed.exact_mode == "also"
        assert parsed.threshold == pytest.approx(0.25)
        assert parsed.disposition == "delete"
        assert parsed.quarantine_dir == str(tmp_path / "quarantine")
        assert parsed.exact_mode_given is True
        assert parsed.threshold_given is True
        assert parsed.disposition_given is True
        assert parsed.quarantine_dir_given is True
        assert parsed.live_mode is True
        assert parsed.auto_start is True
        assert parsed.auto_end is True
        assert parsed.clear_logs is True
        assert parsed.parallel_run is True

    def test_library_stats_card_options_survive_the_driver_argv(
        self, tmp_path: Path
    ) -> None:
        """W4-9: the card's seven settings round-trip with their given flags."""
        import library_stats.utils.cli_args as library_cli

        state = _DriverState(tmp_path)
        state.library_stats_incremental = _Var("Full Scan")
        state.library_stats_camelot = _Var(True)
        state.library_stats_export_csv = _Var(str(tmp_path / "stats.csv"))
        state.library_stats_export_json = _Var(str(tmp_path / "stats.json"))
        state.library_stats_export_m3u = _Var(str(tmp_path / "stats.m3u"))
        state.library_stats_export_html = _Var(str(tmp_path / "stats.html"))
        state.library_stats_export_rekordbox = _Var(str(tmp_path / "stats.xml"))
        state.clear_logs_var = _Var(True)
        state.parallel_var = _Var(True)
        argv = next(
            args
            for specs in (
                arg_builder.build_enrich_args(state),
                arg_builder.build_utility_args(state),
            )
            for _toggle, manifest, args in specs
            if manifest.id == "library_stats"
        )

        parsed = library_cli.parse(["Library_Stats.pyw", *argv])

        assert parsed.folder_path == str(tmp_path)
        assert parsed.refresh is True
        assert parsed.incremental is False
        assert parsed.direct is False
        assert parsed.mode_given is True
        assert parsed.camelot is True
        assert parsed.camelot_given is True
        assert parsed.export_csv == str(tmp_path / "stats.csv")
        assert parsed.export_json == str(tmp_path / "stats.json")
        assert parsed.export_m3u == str(tmp_path / "stats.m3u")
        assert parsed.export_html == str(tmp_path / "stats.html")
        assert parsed.export_rekordbox == str(tmp_path / "stats.xml")
        assert parsed.export_csv_given is True
        assert parsed.export_json_given is True
        assert parsed.export_m3u_given is True
        assert parsed.export_html_given is True
        assert parsed.export_rekordbox_given is True
        assert parsed.live_mode is True
        assert parsed.run_mode_given is True
        assert parsed.auto_start is True
        assert parsed.auto_end is True
        assert parsed.clear_logs is True
        assert parsed.parallel_run is True

    def test_cue_sheet_card_options_survive_the_driver_argv(
        self, tmp_path: Path
    ) -> None:
        """W4-11: the card's three settings round-trip with their given flags."""
        import cue_sheet.utils.cli_args as cue_cli

        state = _DriverState(tmp_path)
        state.cue_sheet_output = _Var("D:/run/album.cue")
        state.cue_sheet_album_title = _Var("Run Album")
        state.cue_sheet_album_artist = _Var("Run Artist")
        state.clear_logs_var = _Var(True)
        state.parallel_var = _Var(True)
        argv = next(
            args
            for specs in (
                arg_builder.build_enrich_args(state),
                arg_builder.build_utility_args(state),
            )
            for _toggle, manifest, args in specs
            if manifest.id == "cue_sheet"
        )

        parsed = cue_cli.parse(["Cue_Sheet_Generator.pyw", *argv])

        assert parsed.folder_path == str(tmp_path)
        assert parsed.output == "D:/run/album.cue"
        assert parsed.album_title == "Run Album"
        assert parsed.album_artist == "Run Artist"
        assert parsed.sheet_file_given is True
        assert parsed.album_title_given is True
        assert parsed.album_artist_given is True
        assert parsed.live_mode is True
        assert parsed.run_mode_given is True
        assert parsed.auto_start is True
        assert parsed.auto_end is True
        assert parsed.clear_logs is True
        assert parsed.parallel_run is True


class TestTheBuilderEmitsAHandshake:
    def test_every_launched_tool_carries_a_mode_flag(self, tmp_path: Path) -> None:
        """Every launched tool is told which mode the driver is in.

        The contract found three builders that emitted no mode flag at all, so
        their windows could not display the driver's live/dry choice. This is
        the lock (F-WP4-1, fixed in D-30): a builder that drops it fails here.
        """
        built = _builder_argv(tmp_path)
        missing = sorted(
            tool_id
            for tool_id, argv in built.items()
            if argv and not (DRIVER_MODE_TOKENS & set(argv))
        )
        assert missing == sorted(NO_MODE_IN_ARGV)

    def test_every_other_launched_tool_carries_a_mode_and_a_pair(
        self, tmp_path: Path
    ) -> None:
        built = _builder_argv(tmp_path)
        checked = [
            tool_id
            for tool_id, argv in built.items()
            if argv and tool_id not in NO_MODE_IN_ARGV
        ]
        assert len(checked) >= 20, checked
        for tool_id in checked:
            tokens = set(built[tool_id])
            assert tokens & DRIVER_MODE_TOKENS, tool_id
            assert tokens & {"--start", "--no-start", "--end", "--no-end"}, tool_id


class TestTheGrammarItself:
    def test_an_option_value_is_never_read_as_the_path(self) -> None:
        # A driver that puts its options first must not make the output path
        # the folder the tool scans.
        handshake = parse_driver_handshake(
            ["prog", "--output-dir", "D:/out", "D:/music", "--dry"],
            {"--output-dir"},
        )
        assert handshake.path == "D:/music"
        assert handshake.mode == "dry"

    def test_a_flag_with_no_value_is_reported_as_missing(self) -> None:
        values, positionals = scan_value_options(["--n-fft"], {"--n-fft"})
        assert values == {"--n-fft": None}
        assert positionals == ()

    def test_the_last_spelling_of_a_pair_wins(self) -> None:
        handshake = parse_driver_handshake(
            ["prog", "D:/music", "--start", "--no-start", "--live"]
        )
        assert handshake.auto_start is False
        assert handshake.live_mode is True

    def test_a_silent_display_flag_is_none_not_false(self) -> None:
        handshake = parse_driver_handshake(["prog", "D:/music", "--dry"])
        assert handshake.clear_logs is None
        assert handshake.parallel_run is None

    def test_the_cd_ripper_accepts_an_argv_with_no_positional_path(self) -> None:
        # Its only path is --output-dir, which the shared grammar treats as an
        # option value, so the handshake must still carry the flags.
        handshake = parse_driver_handshake(
            ["prog", "--output-dir", "D:/out", "--live", "--start", "--end"],
            {"--output-dir"},
        )
        assert handshake.path == ""
        assert handshake.mode == "live"
        assert handshake.auto_start is True
        assert handshake.auto_end is True


#: (launcher, app module, app attribute) — one enrich tool and one utility.
SMOKE_LAUNCHERS: tuple[tuple[str, str, str], ...] = (
    ("BPM_Analyzer.pyw", "bpm_analyzer.app", "BPMAnalyzerApp"),
    ("Library_Stats.pyw", "library_stats.app", "LibraryStatsApp"),
)


class TestALauncherTakesTheHandshake:
    @pytest.mark.parametrize(("launcher", "app_module", "app_attr"), SMOKE_LAUNCHERS)
    def test_the_real_pyw_reaches_window_construction(
        self,
        launcher: str,
        app_module: str,
        app_attr: str,
        tmp_path: Path,
        root: tk.Tk,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Run the shipped launcher source with a driver-shaped argv.

        The launcher's own preamble (venv bootstrap, pre-flight guard, logging)
        is neutralised — it would re-exec the process or open dialogs — and the
        window class is recorded instead of built. Everything between them is
        the shipped code: the real ``parse`` and the real construction call.
        """
        source = (REPO_ROOT / launcher).read_text(encoding="utf-8")
        recorder = MagicMock(name="app_class")
        argv = [launcher, str(tmp_path), "--dry", "--no-start", "--no-end"]
        monkeypatch.setattr(sys, "argv", argv)
        monkeypatch.setattr(
            "audio_suite_shared.venv_bootstrap.ensure_venv_interpreter",
            lambda _root: None,
        )
        monkeypatch.setattr(
            "audio_suite_shared.preflight.guard_or_exit", lambda _root: True
        )
        monkeypatch.setattr(
            "audio_suite_shared.app_bootstrap.configure_logging", lambda _name: None
        )
        monkeypatch.setattr(
            "audio_suite_shared.styles.bootstrap_theme", lambda *a, **k: None
        )
        monkeypatch.setattr(f"{app_module}.{app_attr}", recorder)
        # Load-bearing: without this patch the exec'd launcher builds its own
        # window in-process, and the shared-root lock only inspects the session
        # root, so a second Tk root would go unseen.
        monkeypatch.setattr(tk, "Tk", lambda *a, **k: root)
        monkeypatch.setattr(root, "mainloop", MagicMock())

        exec(
            compile(source, launcher, "exec"),
            {"__name__": "__main__", "__file__": str(REPO_ROOT / launcher)},
        )

        assert recorder.call_count == 1, f"{launcher} did not build a window"
