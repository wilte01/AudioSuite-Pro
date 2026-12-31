"""Sweep: every utility parser option reaches its card or is declared absent.

The per-tool parity tests lock one tool each; this walks every utility tool's
terminal parser options as a set, maps each to the card variable that carries
it, to a shared Run Controls variable, or to a declared "not offered" entry
with a reason.  A new option in a parser fails here until it is listed, and
each tool's declared option map must be non-empty.

Changed in 3.4.0: initial version — the utility card option sweep.
Changed in 3.6.0: the Waveform Editor parser joins the sweep (WP-1).

Changed in 3.7.0: the Stem Separator map lists guitar and piano and the new
``--two-stem``, ``--format``, ``--bit-depth`` and ``--sample-rate`` options
(WP-6).

Changed in 3.8.0: the Tag Field Updater map lists ``--template`` (WP-8).
Changed in 4.1.0: the Stem Separator map lists ``--no-two-stem`` and
``--no-mix`` (W4-5).
Changed in 4.1.0: the Waveform Editor map lists ``--no-in-place`` (W4-6).
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pytest

from audio_suite_shared.tool_plugin import get_registry

REPO_ROOT = Path(__file__).resolve().parents[1]

#: Utility manifest id → its Python package holding ``utils/cli_args.py``.
PARSER_PACKAGES: dict[str, str] = {
    "asx_extractor": "asx_extractor",
    "cd_ripper": "cd_ripper",
    "cue_sheet": "cue_sheet",
    "converter": "music_format_converter",
    "album_art_normalizer": "album_art_normalizer",
    "artwork": "artwork_extractor",
    "tag_editor": "tag_editor",
    "tag_field_updater": "tag_field_updater",
    "library_stats": "library_stats",
    "spectral_viewer": "spectral_viewer",
    # Changed in 3.6.0: the Waveform Editor parser (WP-1).
    "waveform_editor": "waveform_editor",
    "channel_tools": "channel_tools",
    "duplicate_finder": "duplicate_finder",
    "pitch_time": "pitch_time",
    "restoration": "restoration",
    "spectral_repair": "spectral_repair",
    "stem_separator": "stem_separator",
    "audio_joiner": "audio_joiner",
    "file_reorganizer": "file_reorganizer",
    "track_splitter": "track_splitter",
}

#: Utility tools with no first-party launcher parser, with the reason.
NO_PARSER_REASONS: dict[str, str] = {
    "undo_tag_edits": (
        "Undo Tag Edits is opened on demand from its card and has no batch "
        "launcher parser."
    ),
    "example_tool": (
        "Example Tool is a third-party plugin launched through its own entry "
        "point; it declares no first-party parser module."
    ),
}

#: The shared handshake and Run Controls flags every parser may read.  All are
#: carried by the driver's Run Controls strip, not by a card body.
RUN_CONTROL_FLAGS: dict[str, str] = {
    "--live": "util_global_mode",
    "--dry": "util_global_mode",
    "--start": "util_auto_start",
    "--no-start": "util_auto_start",
    "--end": "util_auto_end",
    "--no-end": "util_auto_end",
    "--clear-logs": "util_clear_logs_var",
    "--no-clear-logs": "util_clear_logs_var",
    "--parallel-run": "parallel_var",
    "--no-parallel-run": "parallel_var",
}


@dataclass(frozen=True)
class Mapping:
    """Where one parser option lives on the card side."""

    kind: Literal["card", "run_controls", "not_offered"]
    target: str
    reason: str = ""


def _card(var: str | tuple[str, ...]) -> Mapping:
    """Return a mapping to one or more card variables."""
    return Mapping("card", ",".join(var) if isinstance(var, tuple) else var)


def _not(reason: str) -> Mapping:
    """Return a declared not-offered mapping carrying its reason."""
    return Mapping("not_offered", "", reason)


#: Per-tool option map: every tool-specific flag in that tool's parser.
OPTION_MAP: dict[str, dict[str, Mapping]] = {
    "asx_extractor": {
        "--mode": Mapping("run_controls", "util_global_mode"),
        "--recursive": _card("asx_recursive"),
        "--no-recursive": _card("asx_recursive"),
    },
    "cd_ripper": {
        "--output-dir": _card("cd_ripper_output_dir"),
        "--format": _card("cd_ripper_format"),
        "--quality": _card("cd_ripper_quality"),
        "--verify": _card("cd_ripper_verify"),
        "--read-mode": _card("cd_ripper_read_mode"),
        "--read-attempts": _card("cd_ripper_read_attempts"),
        "--test-and-copy": _card("cd_ripper_test_and_copy"),
        "--tracks": _card("cd_ripper_tracks"),
        "--cue": _card("cd_ripper_cue"),
    },
    "cue_sheet": {
        "--output": _card("cue_sheet_output"),
        "--album-title": _card("cue_sheet_album_title"),
        "--album-artist": _card("cue_sheet_album_artist"),
    },
    "converter": {
        "--quality": _card("converter_quality"),
        "--sample-rate": _card("converter_sample_rate"),
        "--bit-depth": _card("converter_bit_depth"),
        "--delete-originals": _card("converter_delete_originals"),
        "--output-dir": _card("converter_output_dir"),
        "--normalize-mp3": _card("converter_normalize_mp3"),
        "--target-lufs": _card("converter_target_lufs"),
        "--dither": _card("converter_dither"),
        "--no-dither": _card("converter_dither"),
        "--bitrate": _card("converter_bitrate_kbps"),
        "--rate-mode": _card("converter_rate_mode"),
        "--resampler": _card("converter_resampler"),
        "--copy": _card("converter_copy_stream"),
        "--no-copy": _card("converter_copy_stream"),
        "--overwrite": _card("converter_overwrite"),
    },
    "album_art_normalizer": {
        "--size": _card("art_normalizer_size"),
        "--recursive": _card("art_normalizer_recursive"),
        "--no-recursive": _card("art_normalizer_recursive"),
    },
    "artwork": {
        "--name": _card("artwork_sidecar_name"),
        "--force": _card("artwork_force"),
        "--no-force": _card("artwork_force"),
        "--recursive": _card("artwork_recursive"),
        "--no-recursive": _card("artwork_recursive"),
    },
    "tag_editor": {
        "--live": Mapping("run_controls", "util_global_mode"),
        "--dry": Mapping("run_controls", "util_global_mode"),
        "--start": Mapping("run_controls", "util_auto_start"),
        "--no-start": Mapping("run_controls", "util_auto_start"),
        "--end": Mapping("run_controls", "util_auto_end"),
        "--no-end": Mapping("run_controls", "util_auto_end"),
        "--clear-logs": Mapping("run_controls", "util_clear_logs_var"),
        "--no-clear-logs": Mapping("run_controls", "util_clear_logs_var"),
        "--parallel-run": Mapping("run_controls", "parallel_var"),
        "--no-parallel-run": Mapping("run_controls", "parallel_var"),
    },
    "tag_field_updater": {
        "--pattern": _card("tag_field_updater_patterns"),
        "--action-group": _card("tag_field_updater_action_group"),
        "--only-fill-blanks": _card("tag_field_updater_only_fill_blanks"),
        "--overwrite": _card("tag_field_updater_only_fill_blanks"),
        # Changed in 3.8.0: the saved rule template selector (WP-8).
        "--template": _card("tag_field_updater_rule_template"),
    },
    "library_stats": {
        "--incremental": _card("library_stats_incremental"),
        "--refresh": _card("library_stats_incremental"),
        "--direct": _card("library_stats_incremental"),
        "--camelot": _card("library_stats_camelot"),
        "--export-csv": _card("library_stats_export_csv"),
        "--export-json": _card("library_stats_export_json"),
        "--export-m3u": _card("library_stats_export_m3u"),
        "--export-html": _card("library_stats_export_html"),
        # Changed in 3.8.0: the Rekordbox XML collection export (WP-10).
        "--export-rekordbox": _card("library_stats_export_rekordbox"),
    },
    "spectral_viewer": {
        "--output-dir": _card("spectral_output_dir"),
        "--n-fft": _card("spectral_n_fft"),
        "--db-range": _card("spectral_db_range"),
        "--cmap": _card("spectral_cmap"),
        "--start-s": _card("spectral_start_s"),
        "--end-s": _card("spectral_end_s"),
        "--max-freq": _card("spectral_max_freq"),
    },
    "waveform_editor": {
        "--edit": _card("waveform_edits"),
        "--output-dir": _card("waveform_output_dir"),
        "--format": _card("waveform_format"),
        "--in-place": _card("waveform_in_place"),
        "--no-in-place": _card("waveform_in_place"),
    },
    "channel_tools": {
        "--operation": _card("channel_tools_operation"),
        "--width": _card("channel_tools_width"),
        "--source-channel": _card("channel_tools_source_channel"),
        "--invert": _card("channel_tools_invert"),
        "--recursive": _card("channel_tools_recursive"),
        "--no-recursive": _card("channel_tools_recursive"),
    },
    "duplicate_finder": {
        "--on-duplicate": _card("duplicate_disposition"),
        "--threshold": _card("duplicate_threshold"),
        "--exact": _card("duplicate_exact_mode"),
        "--quarantine-dir": _card("duplicate_quarantine_dir"),
    },
    "pitch_time": {
        "--rate": _card("pitch_time_rate"),
        "--semitones": _card("pitch_time_semitones"),
    },
    "restoration": {
        "--mode": _card("restore_mode"),
        # Changed in 3.6.0: the ordered chain flag is on the card; diagnosis is
        # a hand-run preview because it never starts a write batch (WP-3).
        "--stages": _card("restore_stages"),
        "--diagnose": _not(
            "Diagnose only reports measured recommendations and writes nothing; "
            "the Master Driver launches write batches, so diagnosis stays in "
            "the CLI and the Restoration window."
        ),
        "--threshold": _card("restore_threshold"),
        "--max-run-ms": _card("restore_max_run"),
        "--crackle-ratio": _card("restore_crackle_ratio"),
        "--crackle-max-ms": _card("restore_crackle_max_ms"),
        "--wow-drift-cents": _card("restore_wow_drift"),
        "--dereverb-rt60": _card("restore_dereverb_rt60"),
        "--recursive": _card("restoration_recursive"),
        "--no-recursive": _card("restoration_recursive"),
    },
    "spectral_repair": {
        "--op": _card("spectral_repair_op"),
        "--band": _card("spectral_repair_band"),
        "--db": _card("spectral_repair_db"),
        "--start-s": _card("spectral_repair_start"),
        "--end-s": _card("spectral_repair_end"),
        "--method": _card("spectral_repair_method"),
        "--n-fft": _card("spectral_repair_n_fft"),
        "--source": _not(
            "Replace needs a donor file; the card has no donor field and the "
            "editor collects it for a manual Replace."
        ),
    },
    "stem_separator": {
        "--output-dir": _card("stem_separator_output_dir"),
        "--model": _card("stem_separator_model"),
        "--device": _card("stem_separator_device"),
        "--stems": _card(
            (
                "stem_separator_vocals",
                "stem_separator_drums",
                "stem_separator_bass",
                "stem_separator_other",
                "stem_separator_guitar",
                "stem_separator_piano",
            )
        ),
        "--two-stem": _card("stem_separator_two_stem"),
        "--no-two-stem": _card("stem_separator_two_stem"),
        "--format": _card("stem_separator_format"),
        "--bit-depth": _card("stem_separator_bit_depth"),
        "--sample-rate": _card("stem_separator_sample_rate"),
        "--mix": _card("stem_separator_mix"),
        "--no-mix": _card("stem_separator_mix"),
        "--recursive": _card("stem_recursive"),
        "--no-recursive": _card("stem_recursive"),
    },
    "audio_joiner": {
        "--order": _card("audio_joiner_order"),
        "--output": _card("audio_joiner_output"),
        "--gap-ms": _card("audio_joiner_gap_ms"),
        "--crossfade-ms": _card("audio_joiner_crossfade_ms"),
        "--copy": _card("audio_joiner_copy"),
        "--no-copy": _card("audio_joiner_copy"),
    },
    "file_reorganizer": {
        "--output-dir": _card("file_reorg_output_dir"),
        "--action": _card("file_reorg_action"),
        "--specific-pattern": _card("file_reorg_specific_pattern"),
        "--various-pattern": _card("file_reorg_various_pattern"),
    },
    "track_splitter": {
        "--output-dir": _card("track_splitter_output_dir"),
        "--min-silence": _card("track_splitter_min_silence"),
        "--silence-db": _card("track_splitter_silence_db"),
        "--min-track": _card("track_splitter_min_track"),
        "--boundary": _card("track_splitter_boundary"),
        "--naming": _card("track_splitter_naming"),
        "--cue": _card("track_splitter_cue"),
        "--no-cue": _card("track_splitter_cue"),
    },
}


def _parser_flags(package: str) -> set[str]:
    """Return every long option string a tool's parser module mentions."""
    source = (REPO_ROOT / package / "utils" / "cli_args.py").read_text(encoding="utf-8")
    flags: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            value = node.value
            if value.startswith("--") and len(value) < 40 and " " not in value:
                flags.add(value)
    flags.discard("--")
    return flags


def _card_source(tool_id: str) -> str:
    """Return the card module's source for *tool_id*."""
    module = "asx_card" if tool_id == "asx_extractor" else f"{tool_id}_card"
    path = REPO_ROOT / "master_driver" / "ui" / "cards" / f"{module}.py"
    return path.read_text(encoding="utf-8")


def _app_state_source() -> str:
    return (REPO_ROOT / "master_driver" / "state" / "app_state.py").read_text(
        encoding="utf-8"
    )


UTILITY_IDS = tuple(m.id for m in get_registry().driver_by_category("utility"))


def test_every_utility_tool_has_a_parser_or_a_declared_reason() -> None:
    assert set(UTILITY_IDS) == set(PARSER_PACKAGES) | set(NO_PARSER_REASONS)
    assert all(
        PARSER_PACKAGES.get(tid) or NO_PARSER_REASONS[tid].strip()
        for tid in UTILITY_IDS
    )


@pytest.mark.parametrize("tool_id", sorted(PARSER_PACKAGES))
def test_every_parser_option_maps_to_its_card(tool_id: str) -> None:
    declared: dict[str, Mapping] = {}
    for flag, mapping in OPTION_MAP.get(tool_id, {}).items():
        declared[flag] = mapping
    for flag, variable in RUN_CONTROL_FLAGS.items():
        declared.setdefault(flag, Mapping("run_controls", variable))

    assert OPTION_MAP.get(tool_id), f"{tool_id} declared no options at all"
    assert declared, f"{tool_id} has no declared options"
    parser_flags = _parser_flags(PARSER_PACKAGES[tool_id])
    missing = sorted(parser_flags - set(declared))
    assert not missing, (
        f"{tool_id}: parser options with no card mapping or declared reason: "
        + ", ".join(missing)
    )

    card_text = _card_source(tool_id)
    state_text = _app_state_source()
    for flag in sorted(parser_flags):
        mapping = declared[flag]
        if mapping.kind == "not_offered":
            assert mapping.reason.strip(), f"{tool_id}: {flag} has no reason"
            continue
        names = [name for name in mapping.target.split(",") if name]
        assert names, f"{tool_id}: {flag} has no target"
        for name in names:
            assert f"self.{name}" in state_text, (
                f"{tool_id}: {flag} points at unknown state variable {name}"
            )
            if mapping.kind == "card":
                assert name in card_text, (
                    f"{tool_id}: {flag} maps to {name}, which its card never references"
                )
