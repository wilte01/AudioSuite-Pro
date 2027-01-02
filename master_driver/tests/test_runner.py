# Changed in 4.1.0: W4-12 Pitch / Time reads its card values through the shared
# parameter definition and emits only the selected mode flag.
# Changed in 4.1.0: W4-4 Audio Joiner resolves its order against the folder and
# sends its boundary and copy choices explicitly.
# Changed in 4.1.0: W4-3 Tag Field Updater sends its fill choice explicitly.
# Changed in 4.1.0: W2-2 destination message; W3-2 apply-gain; UNDO args lock (3.5.1).
# Changed in 3.5.1: the Album Art Normalizer batch step follows the UTIL Mode.
# Changed in 3.2.0: the Channel Tools entry's sub-folder pair (REC-2).
# Changed in 3.2.0: the Restoration entry's sub-folder pair (REC-2).
# Changed in 3.2.0: the Lyrics Manager entry's sub-folder pair (REC-2).
# Changed in 3.2.0: the Album Art Normalizer entry's sub-folder pair (REC-2).
# Changed in 3.2.0: the Refinery entry's scope pair (REC-3).
# Changed in 2.7.0: the EQ rack, flags and driver emission are locked (F-S1).
# Changed in 3.2.0: the Mood Analyzer entry's sub-folder pair (REC-2).
"""
Tests for master_driver.runner.arg_builder (G-37)
         master_driver.runner.module_runner (G-37)

Strategy — real tkinter, shared session root (see conftest.py)
-------------------------------------------------------------------------------
conftest.py creates one hidden Tk() root for the whole pytest session before
any test module is collected. Most tests here use _make_state(), a hand-built
fake AppState whose fields are plain MagicMock objects (not real tk Vars) and
so don't need a Tk root at all. The one exception is
build_refinery_args' internal tk.BooleanVar(value=True) call (see
TestBuildRefineryArgs.test_toggle_always_truthy below) — that now constructs
a genuine tkinter BooleanVar, which works normally because the shared root
already exists.

Changed in 1.0.1: drops the arg-builder assertions for the removed completeness/detail
flags.

Changed in 1.2.0: covers the fingerprinter ``--musicbrainz`` /
``--write-isrc`` argv.
Changed in 2.0.0: covers the Stem Separator's argv, including its two
required-field cases (no output folder, no stem selected) and the mix flag
(Sprint 6, Item 6.1).
Changed in 2.1.0: the two failing-step tests patch the retry backoff instead of
waiting it out (1 s + 2 s + 3 s each); the assertions are unchanged.
Changed in 2.2.1: pins ``tag_field_updater``'s start/end handshake flags, which
its GUI now binds to the Run Controls strip (U3).

Changed in 2.3.1 (U-03, released in 2.6.0): removes the five retired DSP tools'
argument-shape tests with their builders; the remaining entries' handshakes stay

Changed in 2.4.3: a failed step's dialog also names why the launcher
refused to start, not only its exit code (D-22).

Changed in 3.3.0: pins Album Art Sync's scope pair on the ENRICH card's argv
(``art_sync_recursive``).

Changed in 3.4.0: pins every utility card option the audit found unwired — the
CUE sheet fields, the Library Statistics scan mode and Camelot tick, the Track
Splitter naming pattern, the Spectrum Viewer colour map, the Spectral Repair
selection and the Tag Field Updater filename source.

Changed in 3.7.0: covers the Stem Separator's six-stem model, two-stem flag
and format/bit-depth/sample-rate arguments (WP-6).
pinned.
"""

import os
import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from audio_suite_shared.dsp_eq import EqSettings
from audio_suite_shared.launch_failure import record_launch_failure
from audio_suite_shared.tool_plugin import ToolManifest
from library_stats.utils.cli_args import DIRECT_SCAN, FULL_SCAN, INCREMENTAL_SCAN
from master_driver.runner.arg_builder import (
    REFINERY_STAGES,
    build_enrich_args,
    build_refinery_args,
    build_utility_args,
    get_fingerprinter_api_key_env,
)
from master_driver.runner.module_runner import (
    _clear_logs,
    _suite_root,
    run_modules,
)
from track_splitter.core.models import DEFAULT_NAMING

# ── AppState builder ──────────────────────────────────────────────────────────


def _bool_var(value: bool) -> MagicMock:
    m = MagicMock()
    m.get.return_value = value
    return m


def _str_var(value: str) -> MagicMock:
    m = MagicMock()
    m.get.return_value = value
    return m


def _add_channel_tools_state(state: Any) -> None:
    """Give the Channel Tools card its own settings and scope (REC-2)."""
    state.channel_tools_operation = _str_var("mono_mean")
    state.channel_tools_width = _str_var("100")
    state.channel_tools_source_channel = _str_var("left")
    state.channel_tools_invert = _str_var("both")
    state.channel_tools_recursive = _bool_var(False)


def _add_tag_field_updater_state(state: Any) -> None:
    """Give the Tag Field Updater card its pattern box and saved group."""
    state.tag_field_updater_filename_mode = _bool_var(False)
    state.tag_field_updater_patterns = _str_var("%artist% - %title%")
    state.tag_field_updater_action_group = _str_var("")
    state.tag_field_updater_only_fill_blanks = _bool_var(True)
    state.tag_field_updater_rule_template = _str_var("")


def _add_stem_separator_state(state: Any) -> None:
    """Give the Stem Separator card its destination, device and stems."""
    state.stem_separator_output_dir = _str_var("")
    state.stem_separator_model = _str_var("htdemucs")
    state.stem_separator_device = _str_var("auto")
    state.stem_separator_device_status = _str_var("")
    state.stem_separator_mix = _bool_var(False)
    state.stem_recursive = _bool_var(False)
    _add_channel_tools_state(state)
    state.stem_separator_vocals = _bool_var(True)
    state.stem_separator_drums = _bool_var(True)
    state.stem_separator_bass = _bool_var(True)
    state.stem_separator_other = _bool_var(True)
    # Changed in 3.7.0: the six-stem, two-stem and output-option controls.
    state.stem_separator_guitar = _bool_var(True)
    state.stem_separator_piano = _bool_var(True)
    state.stem_separator_two_stem = _bool_var(False)
    state.stem_separator_format = _str_var("wav")
    state.stem_separator_bit_depth = _str_var("16")
    state.stem_separator_sample_rate = _str_var("model")


def _make_state(
    dir_path="/music",
    global_mode="Dry Run",
    auto_start=False,
    auto_end=False,
    util_global_mode="Dry Run",
    util_auto_start=False,
    util_auto_end=False,
):
    state = MagicMock()
    state.dir_path = _str_var(dir_path)
    state.global_mode = _str_var(global_mode)
    state.auto_start = _bool_var(auto_start)
    state.auto_end = _bool_var(auto_end)
    state.util_global_mode = _str_var(util_global_mode)
    state.util_auto_start = _bool_var(util_auto_start)
    state.util_auto_end = _bool_var(util_auto_end)

    # Driver-only orchestration options (mirrored to children as display
    # flags; never executed by the children themselves).
    state.clear_logs_var = _bool_var(False)
    state.parallel_var = _bool_var(False)
    state.util_clear_logs_var = _bool_var(False)

    # Module toggles (enrich + utility tools)
    for key in (
        "scrubber",
        "fingerprinter",
        "replaygain",
        "album_genre",
        "genre_sync",
        "bpm",
        "tempo",
        "key",
        "mood_analyzer",
        "art",
        "converter",
        "asx_extractor",
        "cd_ripper",
        "library_stats",
        "stem_separator",
        "tag_editor",
        # Changed in 2.5.0: the Track Splitter is a utility tool whose entry
        # reads its toggle and gap settings (F-E4).
        "track_splitter",
        # Changed in 2.5.0: the Audio Joiner reads its toggle and boundary
        # settings (F-E5).
        "audio_joiner",
        # Changed in 3.6.0: the Waveform Editor step (WP-1).
        "waveform_editor",
    ):
        state.module_toggles[key] = _bool_var(True)

    state.converter_toggle = _bool_var(True)
    state.asx_extractor_toggle = _bool_var(True)
    state.cd_ripper_toggle = _bool_var(False)

    # Enrich params
    for name, value in (
        ("scrubber_preserve_lyrics", False),
        ("scrubber_preserve_album_artist", True),
        ("scrubber_preserve_embedded_art", True),
        ("scrubber_recursive", False),
    ):
        setattr(state, name, _bool_var(value))
    state.rg_lufs = _str_var("-16.0")
    state.rg_tag_mode = _str_var("auto")
    state.rg_apply_gain = _bool_var(False)
    state.album_genre_coverage = _str_var("50")
    state.album_genre_recursive = _bool_var(False)
    state.bpm_range_min = _str_var("40")
    state.bpm_range_max = _str_var("220")
    state.bpm_duration = _str_var("30")
    state.tempo_scheme = _str_var("Italian")
    state.key_duration = _str_var("30")
    state.art_res = _str_var("1000")
    state.art_purge = _bool_var(False)
    state.art_sync_recursive = _bool_var(False)
    state.lyrics_provider = _str_var("lrclib")
    state.lyrics_request_timeout = _str_var("10.0")
    state.lyrics_skip_existing = _bool_var(True)
    state.lyrics_plain_fallback = _bool_var(True)
    state.lyrics_parallel = _bool_var(False)
    state.lyrics_workers = _str_var("4")

    # Utility params
    state.converter_output_format = _str_var("mp3")
    state.converter_quality = _str_var("highest")
    state.converter_delete_originals = _bool_var(False)
    state.converter_output_dir = _str_var("")
    (
        state.converter_sample_rate,
        state.converter_bit_depth,
        state.converter_normalize_mp3,
        state.converter_dither,
        state.converter_bitrate_kbps,
        state.converter_rate_mode,
        state.converter_resampler,
        state.converter_copy_stream,
        state.converter_overwrite,
        state.converter_target_lufs,
    ) = (
        _str_var("source"),
        _str_var("auto"),
        _bool_var(False),
        _bool_var(True),
        _str_var(""),
        _str_var("auto"),
        _str_var("soxr"),
        _bool_var(False),
        _str_var("replace"),
        _str_var("-16.0"),
    )
    state.art_normalizer_size = _str_var("800")
    state.art_normalizer_recursive = _bool_var(False)
    (
        state.library_stats_incremental,
        state.library_stats_camelot,
        state.library_stats_export_csv,
        state.library_stats_export_json,
        state.library_stats_export_m3u,
        state.library_stats_export_html,
        state.library_stats_export_rekordbox,
    ) = (
        _str_var(INCREMENTAL_SCAN),
        _bool_var(False),
        _str_var(""),
        _str_var(""),
        _str_var(""),
        _str_var(""),
        _str_var(""),
    )
    state.track_splitter_min_silence = _str_var("700")
    state.track_splitter_silence_db = _str_var("-45")
    state.track_splitter_min_track = _str_var("5000")
    state.track_splitter_boundary = _str_var("midpoint")
    state.track_splitter_naming = _str_var(DEFAULT_NAMING)
    state.track_splitter_output_dir = _str_var("")
    state.track_splitter_cue = _bool_var(True)
    (
        state.cue_sheet_output,
        state.cue_sheet_album_title,
        state.cue_sheet_album_artist,
    ) = (_str_var(""), _str_var(""), _str_var(""))
    # Changed in 4.1.0: the Pitch / Time card reads the shared parameters (W4-12).
    state.pitch_time_mode = _str_var("tempo")
    state.pitch_time_rate = _str_var("1")
    state.pitch_time_semitones = _str_var("0")
    (
        state.spectral_output_dir,
        state.spectral_n_fft,
        state.spectral_db_range,
        state.spectral_cmap,
        state.spectral_start_s,
        state.spectral_end_s,
        state.spectral_max_freq,
    ) = (
        _str_var(""),
        _str_var("2048"),
        _str_var("80"),
        _str_var("magma"),
        _str_var("0"),
        _str_var("0"),
        _str_var("0"),
    )
    (
        state.spectral_repair_op,
        state.spectral_repair_band,
        state.spectral_repair_db,
    ) = (_str_var("attenuate"), _str_var("50-60"), _str_var("-12"))
    (
        state.spectral_repair_start,
        state.spectral_repair_end,
        state.spectral_repair_method,
        state.spectral_repair_n_fft,
    ) = (_str_var("0"), _str_var("0"), _str_var("interpolate"), _str_var("2048"))
    # Changed in 3.6.0: the Waveform Editor card's controls (WP-1).
    state.waveform_edits = _str_var("")
    state.waveform_output_dir = _str_var("")
    state.waveform_format = _str_var("auto")
    state.waveform_in_place = _bool_var(False)
    _add_tag_field_updater_state(state)
    state.audio_joiner_order = _str_var("")
    state.audio_joiner_output = _str_var("")
    state.audio_joiner_gap_ms = _str_var("0")
    state.audio_joiner_crossfade_ms = _str_var("0")
    state.audio_joiner_copy = _bool_var(True)
    state.file_reorg_output_dir = _str_var("")
    state.file_reorg_action = _str_var("copy")
    state.file_reorg_specific_pattern = _str_var("")
    state.file_reorg_various_pattern = _str_var("")
    state.cd_ripper_output_dir = _str_var("")
    state.cd_ripper_format, state.cd_ripper_quality, state.cd_ripper_verify = (
        _str_var("flac"),
        _str_var(""),
        _str_var("twice"),
    )
    state.cd_ripper_read_mode = _str_var("secure")
    state.cd_ripper_read_attempts = _str_var("4")
    state.cd_ripper_test_and_copy = _bool_var(False)
    state.cd_ripper_tracks = _str_var("")
    state.cd_ripper_cue = _bool_var(False)
    state.enhancer_output_dir = _str_var("")
    state.enhancer_preset = _str_var("Moderate")
    state.normalizer_target_lufs = _str_var("-14.0")
    state.normalizer_tolerance = _str_var("0.5")
    state.normalizer_mode = _str_var("normalise")
    state.declick_sensitivity = _str_var("0.25")
    state.declick_max_width = _str_var("5")
    state.trimmer_threshold = _str_var("-50")
    state.trimmer_apply_fade = _bool_var(False)
    state.trimmer_fade_in_ms = _str_var("500")
    state.trimmer_fade_out_ms = _str_var("1000")
    state.restoration_recursive = _bool_var(False)
    _add_stem_separator_state(state)

    # Enrich params (noise reduction + fingerprinter)
    state.nr_reduce_hum = _bool_var(False)
    state.nr_reduce_broadband = _bool_var(False)
    state.nr_hum_frequency = _str_var("60")
    state.nr_hum_harmonics = _str_var("8")
    state.nr_hum_quality = _str_var("30.0")
    state.nr_noise_start = _str_var("0")
    state.nr_noise_end = _str_var("500")
    state.nr_gate_threshold = _str_var("3.0")
    state.fingerprinter_lookup = _bool_var(True)
    (
        state.fingerprinter_write_tags,
        state.fingerprinter_write_mbids,
        state.fingerprinter_musicbrainz,
        state.fingerprinter_write_isrc,
        state.fingerprinter_submit_isrc,
        state.fingerprinter_album_mode,
        state.fingerprinter_recursive,
    ) = (
        _bool_var(False),
        _bool_var(False),
        _bool_var(False),
        _bool_var(False),
        _bool_var(False),
        _bool_var(False),
        _bool_var(False),
    )
    state.fingerprinter_mbid_region = _str_var("")
    state.fingerprinter_threshold = _str_var("0.5")
    state.fingerprinter_max_length = _str_var("120")
    state.fingerprinter_fpcalc = _str_var("")
    state.fingerprinter_api_key = _str_var("")

    # Refinery params
    state.refinery_source = _str_var("/music")
    state.refinery_output = _str_var("")
    state.refinery_auto_start = _bool_var(False)
    state.refinery_auto_end = _bool_var(False)

    return state


def _make_refinery_config():
    config = MagicMock()
    config.declick = True
    config.trim = True
    config.enhance = True
    config.normalise = True
    config.reduce_noise = False
    # A real StageConfig default: unset attributes on a MagicMock are truthy,
    # which would silently enable the EQ stage in every run this fixture builds.
    config.eq = False
    config.eq_params = EqSettings()
    config.enhance_params.preset = "Standard"
    config.declick_params.sensitivity = 0.5
    config.declick_params.max_width_ms = 2
    config.trim_params.threshold = -50.0
    config.trim_params.apply_fade = False
    config.trim_params.fade_in_ms = 500
    config.trim_params.fade_out_ms = 1000
    config.normalise_params.target_lufs = -16.0
    config.normalise_params.tolerance = 1.0
    # A real parameter object: every unset field on a MagicMock is truthy, so
    # ``neural_selected()`` would answer yes for a fixture that means "no noise
    # stage", and the engine's argv would carry a mock's arithmetic (2.8.0).
    from noise_reduction.core.models import NoiseReductionParams

    config.noise_reduction_params = NoiseReductionParams()
    return config


def _make_manifest(tool_id: str = "bpm", standalone: bool = False) -> ToolManifest:
    """Build a minimal ToolManifest for module_runner tests."""
    return ToolManifest(
        id=tool_id,
        name=tool_id.title(),
        category="enrich",
        pyw_filename=f"{tool_id}.pyw",
        description="",
        standalone=standalone,
    )


def _manifest_from_script(script: Path) -> ToolManifest:
    """Build a ToolManifest whose pyw_filename is the script's full path.

    The tests create scripts in tmp_path (an absolute path), so
    pyw_filename must be absolute so run_modules resolves it correctly
    (it uses the path as-is when os.path.isabs is True).
    """
    return ToolManifest(
        id=script.stem,
        name=script.stem,
        category="",
        pyw_filename=str(script),
        description="",
    )


# ═════════════════════════════════════════════════════════════════════════════
# build_enrich_args
# ═════════════════════════════════════════════════════════════════════════════


class TestBuildEnrichArgs:
    def test_returns_list(self):
        state = _make_state()
        assert isinstance(build_enrich_args(state), list)

    def test_returns_eleven_entries(self):
        """One entry per enrich module."""
        state = _make_state()
        assert len(build_enrich_args(state)) == 11

    def test_each_entry_is_three_tuple(self):
        state = _make_state()
        for toggle, manifest, args in build_enrich_args(state):
            assert hasattr(toggle, "get")
            assert hasattr(manifest, "id")
            assert isinstance(args, list)

    def test_dry_flag_in_args_when_dry_run(self):
        state = _make_state(global_mode="Dry Run")
        for _, _, args in build_enrich_args(state):
            assert "--dry" in args

    def test_live_flag_in_args_when_live(self):
        state = _make_state(global_mode="Live Update")
        for _, _, args in build_enrich_args(state):
            assert "--live" in args

    def test_dir_path_in_args(self):
        state = _make_state(dir_path="/my/music")
        for _, _, args in build_enrich_args(state):
            assert "/my/music" in args

    def test_start_flag_when_auto_start(self):
        state = _make_state(auto_start=True)
        for _, _, args in build_enrich_args(state):
            assert "--start" in args

    def test_no_start_flag_when_auto_start_false(self):
        state = _make_state(auto_start=False)
        for _, _, args in build_enrich_args(state):
            assert "--no-start" in args

    def test_end_flag_when_auto_end(self):
        state = _make_state(auto_end=True)
        for _, _, args in build_enrich_args(state):
            assert "--end" in args

    def test_no_end_flag_when_auto_end_false(self):
        state = _make_state(auto_end=False)
        for _, _, args in build_enrich_args(state):
            assert "--no-end" in args

    def test_replaygain_uses_lufs_value(self):
        state = _make_state()
        state.rg_lufs = _str_var("-23.0")
        args_list = build_enrich_args(state)
        rg_entry = next(e for e in args_list if "ReplayGain" in e[1].name)
        assert "-23.0" in rg_entry[2]

    def test_bpm_includes_range(self):
        state = _make_state()
        state.bpm_range_min = _str_var("60")
        state.bpm_range_max = _str_var("180")
        args_list = build_enrich_args(state)
        bpm_entry = next(e for e in args_list if "BPM" in e[1].name)
        assert "--bpm-min" in bpm_entry[2]
        assert "60" in bpm_entry[2]
        assert "--bpm-max" in bpm_entry[2]
        assert "180" in bpm_entry[2]

    def test_lyrics_parallel_flag_toggle(self):
        state = _make_state()
        state.lyrics_parallel = _bool_var(True)
        args_list = build_enrich_args(state)
        lyrics_entry = next(e for e in args_list if "Lyrics" in e[1].name)
        assert "--parallel" in lyrics_entry[2]
        assert "--no-parallel" not in lyrics_entry[2]

    def test_mood_includes_the_subfolder_pair(self):
        state = _make_state()
        state.mood_recursive = _bool_var(True)
        args_list = build_enrich_args(state)
        mood_entry = next(e for e in args_list if e[1].name == "Mood Analyzer")
        assert "--recursive" in mood_entry[2]
        assert "--no-recursive" not in mood_entry[2]

    def test_mood_negative_pair_when_the_switch_is_off(self):
        state = _make_state()
        state.mood_recursive = _bool_var(False)
        args_list = build_enrich_args(state)
        mood_entry = next(e for e in args_list if e[1].name == "Mood Analyzer")
        assert "--no-recursive" in mood_entry[2]
        assert "--recursive" not in mood_entry[2]

    def test_tempo_includes_scheme(self):
        state = _make_state()
        state.tempo_scheme = _str_var("Dance")
        args_list = build_enrich_args(state)
        tempo_entry = next(e for e in args_list if "Tempo" in e[1].name)
        assert "--scheme" in tempo_entry[2]
        assert "Dance" in tempo_entry[2]

    def test_album_genre_includes_coverage(self):
        state = _make_state()
        state.album_genre_coverage = _str_var("75")
        args_list = build_enrich_args(state)
        ag_entry = next(e for e in args_list if "Album Genre" in e[1].name)
        assert "--coverage" in ag_entry[2]
        assert "75" in ag_entry[2]

    def test_album_genre_includes_the_scope_pair(self):
        state = _make_state()
        state.album_genre_recursive = _bool_var(True)
        args_list = build_enrich_args(state)
        ag_entry = next(e for e in args_list if "Album Genre" in e[1].name)
        assert "--recursive" in ag_entry[2]
        assert "--no-recursive" not in ag_entry[2]

    def test_album_art_includes_the_scope_pair(self):
        state = _make_state()
        state.art_sync_recursive = _bool_var(True)
        args_list = build_enrich_args(state)
        art_entry = next(e for e in args_list if "Album Art" in e[1].name)
        assert "--recursive" in art_entry[2]
        assert "--no-recursive" not in art_entry[2]

    def test_album_art_negative_pair_when_scope_is_off(self):
        state = _make_state()
        args_list = build_enrich_args(state)
        art_entry = next(e for e in args_list if "Album Art" in e[1].name)
        assert "--no-recursive" in art_entry[2]

    def test_album_genre_negative_pair_when_scope_is_off(self):
        state = _make_state()
        args_list = build_enrich_args(state)
        ag_entry = next(e for e in args_list if "Album Genre" in e[1].name)
        assert "--no-recursive" in ag_entry[2]
        assert "--recursive" not in ag_entry[2]

    def test_lyrics_includes_all_tool_options(self):
        state = _make_state()
        state.lyrics_provider = _str_var("lrclib")
        state.lyrics_request_timeout = _str_var("15.0")
        state.lyrics_skip_existing = _bool_var(False)
        state.lyrics_plain_fallback = _bool_var(True)
        args_list = build_enrich_args(state)
        lyrics_entry = next(e for e in args_list if "Lyrics" in e[1].name)
        args = lyrics_entry[2]
        assert "--provider" in args
        assert "lrclib" in args
        assert "--request-timeout" in args
        assert "15.0" in args
        assert "--no-skip-existing" in args
        assert "--plain-fallback" in args
        assert "--no-parallel" in args
        assert "--workers" in args
        assert "4" in args
        assert args[:5] == ["/music", "0", "--dry", "--no-start", "--no-end"]

    def test_scrubber_preserve_lyrics_flag(self):
        state = _make_state()
        state.scrubber_preserve_lyrics = _bool_var(True)
        args_list = build_enrich_args(state)
        scrubber_entry = next(e for e in args_list if "Scrubber" in e[1].name)
        assert "--preserve-lyrics" in scrubber_entry[2]

    def test_scrubber_no_preserve_lyrics_flag(self):
        state = _make_state()
        state.scrubber_preserve_lyrics = _bool_var(False)
        args_list = build_enrich_args(state)
        scrubber_entry = next(e for e in args_list if "Scrubber" in e[1].name)
        assert "--no-preserve-lyrics" in scrubber_entry[2]

    def test_scrubber_preserve_album_artist_flag(self):
        state = _make_state()
        state.scrubber_preserve_album_artist = _bool_var(True)
        args_list = build_enrich_args(state)
        scrubber_entry = next(e for e in args_list if "Scrubber" in e[1].name)
        assert "--preserve-album-artist" in scrubber_entry[2]

    def test_scrubber_no_preserve_album_artist_flag(self):
        state = _make_state()
        state.scrubber_preserve_album_artist = _bool_var(False)
        args_list = build_enrich_args(state)
        scrubber_entry = next(e for e in args_list if "Scrubber" in e[1].name)
        assert "--no-preserve-album-artist" in scrubber_entry[2]

    def test_scrubber_preserve_embedded_art_flag(self):
        state = _make_state()
        state.scrubber_preserve_embedded_art = _bool_var(True)
        args_list = build_enrich_args(state)
        scrubber_entry = next(e for e in args_list if "Scrubber" in e[1].name)
        assert "--preserve-embedded-art" in scrubber_entry[2]

    def test_scrubber_no_preserve_embedded_art_flag(self):
        state = _make_state()
        state.scrubber_preserve_embedded_art = _bool_var(False)
        args_list = build_enrich_args(state)
        scrubber_entry = next(e for e in args_list if "Scrubber" in e[1].name)
        assert "--no-preserve-embedded-art" in scrubber_entry[2]

    def test_scrubber_includes_the_subfolder_pair(self):
        state = _make_state()
        state.scrubber_recursive = _bool_var(True)
        args_list = build_enrich_args(state)
        scrubber_entry = next(e for e in args_list if "Scrubber" in e[1].name)
        assert "--recursive" in scrubber_entry[2]
        assert "--no-recursive" not in scrubber_entry[2]

    def test_scrubber_negative_pair_when_the_switch_is_off(self):
        state = _make_state()
        state.scrubber_recursive = _bool_var(False)
        args_list = build_enrich_args(state)
        scrubber_entry = next(e for e in args_list if "Scrubber" in e[1].name)
        assert "--no-recursive" in scrubber_entry[2]
        assert "--recursive" not in scrubber_entry[2]

    def test_art_purge_flag(self):
        state = _make_state()
        state.art_purge = _bool_var(True)
        args_list = build_enrich_args(state)
        art_entry = next(e for e in args_list if "Art" in e[1].name)
        assert "--purge" in art_entry[2]

    def test_art_no_purge_flag(self):
        state = _make_state()
        state.art_purge = _bool_var(False)
        args_list = build_enrich_args(state)
        art_entry = next(e for e in args_list if "Art" in e[1].name)
        assert "--no-purge" in art_entry[2]

    def test_art_embed_size_uses_named_flag(self):
        """Resolution must be passed as --embed-size <value>, not as a
        bare positional."""
        state = _make_state()
        args_list = build_enrich_args(state)
        art_entry = next(e for e in args_list if "Art" in e[1].name)
        assert "--embed-size" in art_entry[2]

    def test_art_embed_size_value_follows_flag(self):
        """The resolution value must immediately follow the --embed-size flag."""
        state = _make_state()
        state.art_res = _str_var("1000")
        args_list = build_enrich_args(state)
        art_entry = next(e for e in args_list if "Art" in e[1].name)
        args = art_entry[2]
        idx = args.index("--embed-size")
        assert args[idx + 1] == "1000"

    def test_art_no_positional_placeholder_in_args(self):
        """The legacy '0' placeholder must not appear in the art argument list."""
        state = _make_state()
        args_list = build_enrich_args(state)
        art_entry = next(e for e in args_list if "Art" in e[1].name)
        assert "0" not in art_entry[2]

    def test_fingerprinter_lookup_flag(self):
        state = _make_state()
        state.fingerprinter_lookup = _bool_var(True)
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        assert "--lookup" in fp_entry[2]

    def test_fingerprinter_no_lookup_flag(self):
        state = _make_state()
        state.fingerprinter_lookup = _bool_var(False)
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        assert "--no-lookup" in fp_entry[2]

    def test_fingerprinter_write_tags_flag(self):
        state = _make_state()
        state.fingerprinter_write_tags = _bool_var(True)
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        assert "--write-tags" in fp_entry[2]

    def test_fingerprinter_write_mbids_flag(self):
        state = _make_state()
        state.fingerprinter_write_mbids = _bool_var(True)
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        assert "--write-mbids" in fp_entry[2]
        assert "--no-write-mbids" not in fp_entry[2]

    def test_fingerprinter_no_write_mbids_flag(self):
        state = _make_state()
        state.fingerprinter_write_mbids = _bool_var(False)
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        assert "--no-write-mbids" in fp_entry[2]

    def test_fingerprinter_musicbrainz_flag(self):
        state = _make_state()
        state.fingerprinter_musicbrainz = _bool_var(True)
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        assert "--musicbrainz" in fp_entry[2]
        assert "--no-musicbrainz" not in fp_entry[2]

    def test_fingerprinter_no_musicbrainz_flag(self):
        state = _make_state()
        state.fingerprinter_musicbrainz = _bool_var(False)
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        assert "--no-musicbrainz" in fp_entry[2]

    def test_fingerprinter_write_isrc_flag(self):
        state = _make_state()
        state.fingerprinter_write_isrc = _bool_var(True)
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        assert "--write-isrc" in fp_entry[2]
        assert "--no-write-isrc" not in fp_entry[2]

    def test_fingerprinter_submit_isrc_flag(self):
        state = _make_state()
        state.fingerprinter_submit_isrc = _bool_var(True)
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        assert "--submit-isrc" in fp_entry[2]
        assert "--no-submit-isrc" not in fp_entry[2]

    def test_fingerprinter_no_submit_isrc_flag(self):
        state = _make_state()
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        assert "--no-submit-isrc" in fp_entry[2]

    def test_fingerprinter_album_mode_flag(self):
        state = _make_state()
        state.fingerprinter_album_mode = _bool_var(True)
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        assert "--album-mode" in fp_entry[2]
        assert "--no-album-mode" not in fp_entry[2]

    def test_fingerprinter_no_album_mode_flag(self):
        state = _make_state()
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        assert "--no-album-mode" in fp_entry[2]

    def test_fingerprinter_mbid_region_flag_when_set(self):
        state = _make_state()
        state.fingerprinter_mbid_region = _str_var("GB")
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        args = fp_entry[2]
        assert "--mbid-region" in args
        assert "GB" == args[args.index("--mbid-region") + 1]

    def test_fingerprinter_params_in_args(self):
        state = _make_state()
        state.fingerprinter_threshold = _str_var("0.75")
        state.fingerprinter_max_length = _str_var("90")
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        args = fp_entry[2]
        assert "0.75" == args[args.index("--threshold") + 1]
        assert "90" == args[args.index("--max-length") + 1]

    def test_fingerprinter_omits_optional_when_empty(self):
        state = _make_state()
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        assert "--fpcalc" not in fp_entry[2]
        assert "--api-key" not in fp_entry[2]

    def test_fingerprinter_optional_flags_when_set(self):
        state = _make_state()
        state.fingerprinter_fpcalc = _str_var("/opt/bin/fpcalc")
        state.fingerprinter_api_key = _str_var("test-key")
        args_list = build_enrich_args(state)
        fp_entry = next(e for e in args_list if "Audio Fingerprinter" in e[1].name)
        assert "--fpcalc" in fp_entry[2]
        assert "/opt/bin/fpcalc" in fp_entry[2]
        # --api-key must NOT be in argv (exposes the key to process listing).
        # Instead, the key is passed via ACOUSTID_API_KEY env var.
        assert "--api-key" not in fp_entry[2]
        env = get_fingerprinter_api_key_env(state)
        assert env["fingerprinter"]["ACOUSTID_API_KEY"] == "test-key"


# ═════════════════════════════════════════════════════════════════════════════
# build_utility_args
# ═════════════════════════════════════════════════════════════════════════════


class TestBuildUtilityArgs:
    def test_returns_list(self):
        state = _make_state()
        assert isinstance(build_utility_args(state), list)

    def test_returns_one_spec_per_util_card(self):
        state = _make_state()
        from audio_suite_shared.tool_plugin import (
            get_registry,
            utility_tab_manifests,
        )

        expected = len(
            utility_tab_manifests(get_registry().driver_by_category("utility"))
        )
        specs = build_utility_args(state)
        assert len(specs) == expected
        assert all(m.id != "undo_tag_edits" for _t, m, _a in specs)

    def test_converter_entry_present(self):
        state = _make_state()
        manifests = [e[1] for e in build_utility_args(state)]
        assert any(m.pyw_filename == "Music_Format_Converter.pyw" for m in manifests)

    def test_asx_entry_present(self):
        state = _make_state()
        manifests = [e[1] for e in build_utility_args(state)]
        assert any(m.pyw_filename == "ASX_Playlist_Extractor.pyw" for m in manifests)

    def test_converter_dry_mode_flag(self):
        state = _make_state(util_global_mode="Dry Run")
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "--dry" in conv_entry[2]

    def test_converter_live_mode_flag(self):
        state = _make_state(util_global_mode="Live Update")
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "--live" in conv_entry[2]

    def test_converter_output_format_in_args(self):
        state = _make_state()
        state.converter_output_format = _str_var("flac")
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "flac" in conv_entry[2]

    def test_converter_quality_in_args(self):
        state = _make_state()
        state.converter_quality = _str_var("medium")
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "medium" in conv_entry[2]

    def test_converter_delete_originals_flag(self):
        state = _make_state()
        state.converter_delete_originals = _bool_var(True)
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "--delete-originals" in conv_entry[2]

    def test_converter_output_dir_in_args_when_set(self):
        state = _make_state()
        state.converter_output_dir = _str_var("/output/dir")
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "--output-dir" in conv_entry[2]
        assert "/output/dir" in conv_entry[2]

    def test_converter_no_output_dir_when_empty(self):
        state = _make_state()
        state.converter_output_dir = _str_var("")
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "--output-dir" not in conv_entry[2]

    def test_asx_live_mode_uses_execute_label(self):
        state = _make_state(util_global_mode="Live Update")
        args_list = build_utility_args(state)
        asx_entry = next(e for e in args_list if "ASX" in e[1].name)
        assert "Execute Extraction" in " ".join(asx_entry[2])

    def test_asx_dry_mode_uses_dry_run_label(self):
        state = _make_state(util_global_mode="Dry Run")
        args_list = build_utility_args(state)
        asx_entry = next(e for e in args_list if "ASX" in e[1].name)
        assert "Dry Run" in " ".join(asx_entry[2])

    def test_converter_sample_rate_flag_when_not_source(self):
        state = _make_state()
        state.converter_sample_rate = _str_var("48000")
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "--sample-rate" in conv_entry[2]

    def test_converter_no_sample_rate_flag_when_source(self):
        state = _make_state()
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "--sample-rate" not in conv_entry[2]

    def test_converter_bit_depth_flag_when_not_auto(self):
        state = _make_state()
        state.converter_bit_depth = _str_var("24")
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "--bit-depth" in conv_entry[2]

    def test_converter_no_bit_depth_flag_when_auto(self):
        state = _make_state()
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "--bit-depth" not in conv_entry[2]

    def test_converter_no_dither_flag_when_dither_is_off(self):
        state = _make_state()
        state.converter_dither = _bool_var(False)
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "--no-dither" in conv_entry[2]

    def test_converter_no_dither_flag_absent_when_dither_is_on(self):
        state = _make_state()
        state.converter_dither = _bool_var(True)
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "--no-dither" not in conv_entry[2]

    def test_converter_normalize_mp3_flag(self):
        state = _make_state()
        state.converter_normalize_mp3 = _bool_var(True)
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "--normalize-mp3" in conv_entry[2]

    def test_converter_target_lufs_in_args(self):
        state = _make_state()
        state.converter_target_lufs = _str_var("-14.0")
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert "--target-lufs" in conv_entry[2]
        assert "-14.0" == conv_entry[2][conv_entry[2].index("--target-lufs") + 1]

    # Changed in 3.6.0: the WP-4 encoding options on the converter card.
    def test_converter_bitrate_and_rate_mode_in_args(self):
        state = _make_state()
        state.converter_bitrate_kbps = _str_var("192")
        state.converter_rate_mode = _str_var("cbr")
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        args = conv_entry[2]
        assert args[args.index("--bitrate") + 1] == "192"
        assert args[args.index("--rate-mode") + 1] == "cbr"

    def test_converter_resampler_copy_and_overwrite_in_args(self):
        state = _make_state()
        state.converter_resampler = _str_var("swr")
        state.converter_copy_stream = _bool_var(True)
        state.converter_overwrite = _str_var("rename")
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        args = conv_entry[2]
        assert args[args.index("--resampler") + 1] == "swr"
        assert "--copy" in args
        assert args[args.index("--overwrite") + 1] == "rename"

    def test_converter_new_flags_absent_by_default(self):
        state = _make_state()
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        args = conv_entry[2]
        flags = (
            "--bitrate",
            "--rate-mode",
            "--resampler",
            "--copy",
            "--overwrite",
        )
        for flag in flags:
            assert flag not in args, flag

    def test_converter_invalid_pair_blocks_the_step(self):
        state = _make_state()
        state.converter_output_format = _str_var("wma")
        state.converter_rate_mode = _str_var("vbr")
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert conv_entry[2] == []
        assert "WMA does not support VBR" in getattr(conv_entry[2], "reason", "")

    def test_converter_non_numeric_bitrate_blocks_the_step(self):
        state = _make_state()
        state.converter_bitrate_kbps = _str_var("fast")
        args_list = build_utility_args(state)
        conv_entry = next(e for e in args_list if "Converter" in e[1].name)
        assert conv_entry[2] == []
        assert "whole number of kbps" in getattr(conv_entry[2], "reason", "")

    def test_art_normalizer_size_in_args(self):
        state = _make_state()
        state.art_normalizer_size = _str_var("1000")
        args_list = build_utility_args(state)
        art_entry = next(e for e in args_list if "Album Art Normalizer" in e[1].name)
        args = art_entry[2]
        assert "--size" in args
        assert "1000" == args[args.index("--size") + 1]

    def test_cd_ripper_format_in_args(self):
        state = _make_state()
        args_list = build_utility_args(state)
        rip_entry = next(e for e in args_list if "CD Ripper" in e[1].name)
        assert "--format" in rip_entry[2]

    def test_cd_ripper_tracks_when_set(self):
        state = _make_state()
        state.cd_ripper_tracks = _str_var("1,3,5")
        args_list = build_utility_args(state)
        rip_entry = next(e for e in args_list if "CD Ripper" in e[1].name)
        assert "--tracks" in rip_entry[2]

    def test_cd_ripper_cue_flag(self):
        state = _make_state()
        state.cd_ripper_cue = _bool_var(True)
        args_list = build_utility_args(state)
        rip_entry = next(e for e in args_list if "CD Ripper" in e[1].name)
        assert "--cue" in rip_entry[2]

    def test_cd_ripper_quality_in_args(self):
        """Changed in 3.4.0: the card's chosen level reaches the ripper."""
        state = _make_state()
        state.cd_ripper_quality = _str_var("Level 5 (balanced)")
        args_list = build_utility_args(state)
        rip_entry = next(e for e in args_list if "CD Ripper" in e[1].name)
        args = rip_entry[2]
        assert args[args.index("--quality") + 1] == "Level 5 (balanced)"

    def test_cd_ripper_leaves_quality_to_the_format_when_unset(self):
        state = _make_state()
        args_list = build_utility_args(state)
        rip_entry = next(e for e in args_list if "CD Ripper" in e[1].name)
        assert "--quality" not in rip_entry[2]

    def test_cd_ripper_verify_mode_in_args(self):
        """Changed in 3.4.0: the card's Verify Rips row reaches the ripper."""
        state = _make_state()
        state.cd_ripper_verify = _str_var("accuraterip")
        args_list = build_utility_args(state)
        rip_entry = next(e for e in args_list if "CD Ripper" in e[1].name)
        args = rip_entry[2]
        assert args[args.index("--verify") + 1] == "accuraterip"

    def test_cd_ripper_verify_defaults_to_twice(self):
        state = _make_state()
        args_list = build_utility_args(state)
        rip_entry = next(e for e in args_list if "CD Ripper" in e[1].name)
        args = rip_entry[2]
        assert args[args.index("--verify") + 1] == "twice"

    def test_cd_ripper_wp9_read_options_reach_args(self):
        state = _make_state()
        state.cd_ripper_read_mode = _str_var("paranoid")
        state.cd_ripper_read_attempts = _str_var("6")
        state.cd_ripper_test_and_copy = _bool_var(True)
        args_list = build_utility_args(state)
        rip_entry = next(e for e in args_list if "CD Ripper" in e[1].name)
        args = rip_entry[2]
        assert args[args.index("--read-mode") + 1] == "paranoid"
        assert args[args.index("--read-attempts") + 1] == "6"
        assert "--test-and-copy" in args

    def test_library_stats_incremental_when_selected(self):
        state = _make_state()
        state.library_stats_incremental = _str_var(INCREMENTAL_SCAN)
        args_list = build_utility_args(state)
        stats_entry = next(e for e in args_list if "Library Statistics" in e[1].name)
        assert "--incremental" in stats_entry[2]

    def test_library_stats_direct_scan_sends_its_own_flag(self):
        state = _make_state()
        state.library_stats_incremental = _str_var(DIRECT_SCAN)
        args_list = build_utility_args(state)
        stats_entry = next(e for e in args_list if "Library Statistics" in e[1].name)
        assert "--direct" in stats_entry[2]
        assert "--incremental" not in stats_entry[2]
        assert "--refresh" not in stats_entry[2]

    def test_library_stats_full_scan_rebuilds_the_cache(self):
        state = _make_state()
        state.library_stats_incremental = _str_var(FULL_SCAN)
        args_list = build_utility_args(state)
        stats_entry = next(e for e in args_list if "Library Statistics" in e[1].name)
        assert "--refresh" in stats_entry[2]

    def test_library_stats_camelot_flag(self):
        state = _make_state()
        state.library_stats_camelot = _bool_var(True)
        args_list = build_utility_args(state)
        stats_entry = next(e for e in args_list if "Library Statistics" in e[1].name)
        assert "--camelot" in stats_entry[2]

    def test_cue_sheet_fields_in_args(self):
        """Changed in 3.4.0: the card's sheet target and album fields travel.

        Changed in 4.1.0: W4-11 always emits the three options, including a
        blank value, so the window uses the card value rather than a saved one.
        """
        state = _make_state()
        state.cue_sheet_output = _str_var("  D:/album.cue  ")
        state.cue_sheet_album_title = _str_var(" Album ")
        state.cue_sheet_album_artist = _str_var("Artist")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "cue_sheet")[2]
        assert args[args.index("--output") + 1] == "D:/album.cue"
        assert args[args.index("--album-title") + 1] == "Album"
        assert args[args.index("--album-artist") + 1] == "Artist"

    def test_cue_sheet_blank_fields_are_still_passed(self):
        """Changed in 4.1.0: W4-11 passes blank card fields, not no option."""
        state = _make_state()
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "cue_sheet")[2]
        assert args[args.index("--output") + 1] == ""
        assert args[args.index("--album-title") + 1] == ""
        assert args[args.index("--album-artist") + 1] == ""

    def test_pitch_time_tempo_args_use_the_shared_rate_flag(self):
        state = _make_state()
        state.pitch_time_mode = _str_var("tempo")
        state.pitch_time_rate = _str_var(" 1.250 ")
        state.pitch_time_semitones = _str_var("-2")
        args = next(
            entry[2]
            for entry in build_utility_args(state)
            if entry[1].id == "pitch_time"
        )
        assert args[args.index("--rate") + 1] == "1.25"
        assert "--semitones" not in args

    def test_pitch_time_pitch_args_use_the_shared_semitones_flag(self):
        state = _make_state()
        state.pitch_time_mode = _str_var("pitch")
        state.pitch_time_rate = _str_var("1.5")
        state.pitch_time_semitones = _str_var(" -2.0 ")
        args = next(
            entry[2]
            for entry in build_utility_args(state)
            if entry[1].id == "pitch_time"
        )
        assert args[args.index("--semitones") + 1] == "-2"
        assert "--rate" not in args

    def test_pitch_time_bad_values_fall_back_to_the_shared_defaults(self):
        state = _make_state()
        state.pitch_time_mode = _str_var("bogus")
        state.pitch_time_rate = _str_var("")
        state.pitch_time_semitones = _str_var("")
        args = next(
            entry[2]
            for entry in build_utility_args(state)
            if entry[1].id == "pitch_time"
        )
        assert args[args.index("--rate") + 1] == "1"
        assert "--semitones" not in args

    def test_track_splitter_naming_in_args(self):
        """Changed in 3.4.0: the card's naming pattern reaches the run."""
        state = _make_state()
        state.track_splitter_naming = _str_var("{track} {title}")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "track_splitter")[2]
        assert args[args.index("--naming") + 1] == "{track} {title}"

    def test_track_splitter_bad_naming_reports_its_reason(self):
        """Changed in 3.4.0: a bad naming pattern blocks with the tool's reason."""
        state = _make_state()
        state.track_splitter_naming = _str_var("{unknown}")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "track_splitter")[2]
        assert args == []
        assert "Unknown naming field" in args.reason

    def test_audio_joiner_sends_zero_boundaries_and_explicit_copy(self):
        """Changed in 4.1.0: W4-4 sends card values so saved ones do not leak."""
        state = _make_state()
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "audio_joiner")[2]

        assert args[args.index("--order") + 1] == ""
        assert args[args.index("--output") + 1] == ""
        assert args[args.index("--gap-ms") + 1] == "0"
        assert args[args.index("--crossfade-ms") + 1] == "0"
        assert "--copy" in args
        assert "--no-copy" not in args

    def test_audio_joiner_sends_the_cards_values(self):
        state = _make_state()
        state.audio_joiner_output = _str_var(" D:/out.wav ")
        state.audio_joiner_gap_ms = _str_var("300")
        state.audio_joiner_crossfade_ms = _str_var("0")
        state.audio_joiner_copy = _bool_var(False)
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "audio_joiner")[2]

        assert args[args.index("--output") + 1] == "D:/out.wav"
        assert args[args.index("--gap-ms") + 1] == "300"
        assert args[args.index("--crossfade-ms") + 1] == "0"
        assert "--no-copy" in args
        assert "--copy" not in args

    def test_audio_joiner_resolves_the_order_against_the_folder(self, tmp_path):
        state = _make_state(dir_path=str(tmp_path))
        names = ["1-03 Johnny, Don't Do It.mp3", "b.wav"]
        for name in names:
            (tmp_path / name).write_bytes(b"")
        state.audio_joiner_order = _str_var(names[0])
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "audio_joiner")[2]

        assert args[args.index("--order") + 1] == f"{names[0]},{names[1]}"

    def test_audio_joiner_sends_an_empty_order_when_it_resolves_empty(self, tmp_path):
        state = _make_state(dir_path=str(tmp_path))
        state.audio_joiner_order = _str_var("gone.wav")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "audio_joiner")[2]

        assert args[args.index("--order") + 1] == ""

    def test_spectral_viewer_bad_window_reports_its_reason(self):
        """Changed in 3.4.0: typed bounds block with the viewer's reason."""
        state = _make_state()
        state.spectral_start_s = _str_var("-1")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "spectral_viewer")[2]
        assert args == []
        assert args.reason == "Start must be 0 or greater."

        state.spectral_start_s = _str_var("0")
        state.spectral_end_s = _str_var("5")
        state.spectral_start_s = _str_var("5")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "spectral_viewer")[2]
        assert args.reason == "End must be later than start."

        state.spectral_start_s = _str_var("0")
        state.spectral_end_s = _str_var("601")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "spectral_viewer")[2]
        assert args.reason == "End must be 600 seconds or less."

        state.spectral_start_s = _str_var("601")
        state.spectral_end_s = _str_var("0")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "spectral_viewer")[2]
        assert args.reason == "Start must be 600 seconds or less."

        state.spectral_start_s = _str_var("0")
        state.spectral_max_freq = _str_var("-10")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "spectral_viewer")[2]
        assert args.reason == "Max frequency must be 0 or greater."

        state.spectral_max_freq = _str_var("not-a-number")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "spectral_viewer")[2]
        assert args.reason == "Start, end and max frequency must be numbers."

        state.spectral_max_freq = _str_var("0")
        state.spectral_end_s = _str_var("600")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "spectral_viewer")[2]
        assert args[:4] == ["/music", "--dry", "--no-start", "--no-end"]

    def test_spectral_viewer_cmap_in_args(self):
        """Changed in 3.4.0: the card's colour map reaches the renderer."""
        state = _make_state()
        state.spectral_cmap = _str_var("viridis")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "spectral_viewer")[2]
        assert args[args.index("--cmap") + 1] == "viridis"

    def test_spectral_viewer_time_window_and_max_freq_in_args(self):
        """Changed in 3.4.0: the card's slice and ceiling reach the renderer."""
        state = _make_state()
        state.spectral_start_s = _str_var("1.5")
        state.spectral_end_s = _str_var("2.5")
        state.spectral_max_freq = _str_var("4000")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "spectral_viewer")[2]
        assert args[args.index("--start-s") + 1] == "1.5"
        assert args[args.index("--end-s") + 1] == "2.5"
        assert args[args.index("--max-freq") + 1] == "4000"

    def test_waveform_editor_emits_edit_and_options(self):
        """Changed in 3.6.0: the saved script and output rules reach the run.

        Changed in 4.1.0: every shared option is explicit, so a false card
        value overrides a saved true setting (W4-6).
        """
        state = _make_state()
        state.waveform_edits = _str_var("crop:0-1,gain:-3")
        state.waveform_output_dir = _str_var("D:/out")
        state.waveform_format = _str_var("flac")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "waveform_editor")[2]
        assert args[:4] == ["/music", "--dry", "--no-start", "--no-end"]
        assert args[args.index("--edit") + 1] == "crop:0-1,gain:-3"
        assert args[args.index("--output-dir") + 1] == "D:/out"
        assert args[args.index("--format") + 1] == "flac"
        assert "--no-in-place" in args
        assert "--in-place" not in args

    def test_waveform_editor_in_place_reaches_args(self):
        """Changed in 3.6.0: the in-place tick reaches the run without copies."""
        state = _make_state()
        state.waveform_edits = _str_var("gain:-1")
        state.waveform_in_place = _bool_var(True)
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "waveform_editor")[2]
        assert "--in-place" in args
        assert "--no-in-place" not in args
        assert args[args.index("--output-dir") + 1] == ""
        assert args[args.index("--format") + 1] == "auto"

    def test_waveform_editor_blocks_a_bad_script(self):
        """Changed in 3.6.0: a blank or malformed script blocks the step."""
        state = _make_state()
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "waveform_editor")[2]
        assert args == []
        assert "at least one edit" in args.reason

        state.waveform_edits = _str_var("nope:0-1")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "waveform_editor")[2]
        assert args == []
        assert "Unknown edit operation" in args.reason

    def test_waveform_editor_blocks_in_place_with_output_folder(self):
        """Changed in 3.6.0: in-place and an output folder conflict."""
        state = _make_state()
        state.waveform_edits = _str_var("gain:-1")
        state.waveform_output_dir = _str_var("D:/out")
        state.waveform_in_place = _bool_var(True)
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "waveform_editor")[2]
        assert args == []
        assert "output folder" in args.reason

    def test_waveform_editor_emits_explicit_defaults(self):
        """Changed in 3.6.0: auto format, no folder and copy mode add no args.

        Changed in 4.1.0: the defaults are sent explicitly (W4-6).
        """
        state = _make_state()
        state.waveform_edits = _str_var("crop:0-1")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "waveform_editor")[2]
        assert args == [
            "/music",
            "--dry",
            "--no-start",
            "--no-end",
            "--edit",
            "crop:0-1",
            "--output-dir",
            "",
            "--format",
            "auto",
            "--no-in-place",
            "--no-clear-logs",
            "--no-parallel-run",
        ]

    def test_spectral_repair_selection_in_args(self):
        """Changed in 3.4.0: the card's selection and FFT size travel."""
        state = _make_state()
        state.spectral_repair_start = _str_var("1.5")
        state.spectral_repair_end = _str_var("2.5")
        state.spectral_repair_method = _str_var("spectral")
        state.spectral_repair_n_fft = _str_var("4096")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "spectral_repair")[2]
        assert args[args.index("--start-s") + 1] == "1.5"
        assert args[args.index("--end-s") + 1] == "2.5"
        assert args[args.index("--method") + 1] == "spectral"
        assert args[args.index("--n-fft") + 1] == "4096"

    def test_tag_field_updater_pattern_in_args(self):
        """Changed in 3.4.0: the card's filename source reaches the window."""
        state = _make_state()
        state.tag_field_updater_filename_mode = _bool_var(True)
        state.tag_field_updater_patterns = _str_var(
            "%artist% - %title%\n%artist%_%title%"
        )
        state.tag_field_updater_action_group = _str_var("Bandcamp")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "tag_field_updater")[2]
        # Changed in 3.4.0: one flag per line, in the box's order.
        assert args[args.index("--pattern") + 1] == "%artist% - %title%"
        assert args[args.index("--pattern", args.index("--pattern") + 1) + 1] == (
            "%artist%_%title%"
        )
        assert args[args.index("--action-group") + 1] == "Bandcamp"

    def test_tag_field_updater_needs_a_pattern_when_the_mode_is_ticked(self):
        """Changed in 3.4.0: a blank box blocks the step, as the window does."""
        state = _make_state()
        state.tag_field_updater_filename_mode = _bool_var(True)
        state.tag_field_updater_patterns = _str_var("  \n\n")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "tag_field_updater")[2]
        assert args == []
        assert "Filename patterns are required" in args.reason

    def test_tag_field_updater_pattern_is_off_by_default(self):
        state = _make_state()
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "tag_field_updater")[2]
        assert "--pattern" not in args

    def test_tag_field_updater_rule_template_in_args(self):
        """Changed in 3.8.0: a saved rule template reaches the run as --template."""
        state = _make_state()
        state.tag_field_updater_filename_mode = _bool_var(True)
        state.tag_field_updater_patterns = _str_var("%artist% - %title%")
        state.tag_field_updater_action_group = _str_var("Bandcamp")
        state.tag_field_updater_rule_template = _str_var("GenreClean")
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "tag_field_updater")[2]
        assert args[args.index("--template") + 1] == "GenreClean"
        assert "--pattern" not in args
        assert "--action-group" not in args

    def test_tag_field_updater_overwrite_flag(self):
        state = _make_state()
        state.tag_field_updater_only_fill_blanks = _bool_var(False)
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "tag_field_updater")[2]
        assert "--overwrite" in args

    def test_tag_field_updater_sends_default_fill_choice_explicitly(self):
        """Changed in 4.1.0: the card value travels even when it is the default."""
        state = _make_state()
        state.tag_field_updater_filename_mode = _bool_var(True)
        state.tag_field_updater_patterns = _str_var("%artist% - %title%")
        state.tag_field_updater_only_fill_blanks = _bool_var(True)
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "tag_field_updater")[2]
        assert "--only-fill-blanks" in args
        assert "--overwrite" not in args

    def test_tag_field_updater_template_sends_fill_choice_explicitly(self):
        state = _make_state()
        state.tag_field_updater_rule_template = _str_var("GenreClean")
        state.tag_field_updater_only_fill_blanks = _bool_var(True)
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "tag_field_updater")[2]
        assert "--only-fill-blanks" in args
        assert "--overwrite" not in args

    def test_library_stats_exports_when_set(self):
        state = _make_state()
        state.library_stats_export_csv = _str_var("/tmp/stats.csv")
        state.library_stats_export_json = _str_var("/tmp/stats.json")
        state.library_stats_export_m3u = _str_var("/tmp/stats.m3u")
        state.library_stats_export_html = _str_var("/tmp/stats.html")
        state.library_stats_export_rekordbox = _str_var("/tmp/stats.xml")
        args_list = build_utility_args(state)
        stats_entry = next(e for e in args_list if "Library Statistics" in e[1].name)
        assert "--export-csv" in stats_entry[2]
        assert "--export-json" in stats_entry[2]
        # Changed in 3.4.0: the two playlist exports the card now offers.
        assert "--export-m3u" in stats_entry[2]
        assert "--export-html" in stats_entry[2]
        # Changed in 3.8.0: the Rekordbox XML collection export (WP-10).
        assert "--export-rekordbox" in stats_entry[2]

    def test_file_reorganizer_action_in_args(self):
        state = _make_state()
        state.file_reorg_output_dir = _str_var("/tmp/out")
        state.file_reorg_action = _str_var("move")
        args_list = build_utility_args(state)
        reorg_entry = next(e for e in args_list if "File Reorganizer" in e[1].name)
        assert "--action" in reorg_entry[2]

    def test_file_reorganizer_needs_an_output_dir(self):
        """Changed in 3.4.0: a blank destination blocks the step, as the window does."""
        state = _make_state()
        args_list = build_utility_args(state)
        reorg_entry = next(e for e in args_list if "File Reorganizer" in e[1].name)
        assert reorg_entry[2] == []
        assert "Destination Directory" in reorg_entry[2].reason

        state.file_reorg_output_dir = _str_var("/tmp/out")
        args_list = build_utility_args(state)
        reorg_entry = next(e for e in args_list if "File Reorganizer" in e[1].name)
        assert reorg_entry[2][reorg_entry[2].index("--output-dir") + 1] == "/tmp/out"

    def test_duplicate_finder_always_sends_the_quarantine_dir(self):
        """Changed in 4.1.0: W4-8 always passes the folder explicitly.

        A blank value overrides a saved path in the window's shared store;
        the option is no longer tied to the quarantine disposition.
        """
        state = _make_state()
        state.duplicate_quarantine_dir = _str_var("/tmp/quarantine")
        state.duplicate_disposition = _str_var("delete")
        args_list = build_utility_args(state)
        dup_entry = next(e for e in args_list if "Duplicate Finder" in e[1].name)
        assert dup_entry[2][dup_entry[2].index("--quarantine-dir") + 1] == (
            "/tmp/quarantine"
        )

        state.duplicate_quarantine_dir = _str_var("  ")
        args_list = build_utility_args(state)
        dup_entry = next(e for e in args_list if "Duplicate Finder" in e[1].name)
        assert dup_entry[2][dup_entry[2].index("--quarantine-dir") + 1] == ""

    def test_file_reorganizer_patterns_when_set(self):
        state = _make_state()
        state.file_reorg_output_dir = _str_var("/tmp/out")
        state.file_reorg_specific_pattern = _str_var("{Artist}/{Album}")
        state.file_reorg_various_pattern = _str_var("VA/{Album}")
        args_list = build_utility_args(state)
        reorg_entry = next(e for e in args_list if "File Reorganizer" in e[1].name)
        assert "--specific-pattern" in reorg_entry[2]
        assert "--various-pattern" in reorg_entry[2]

    def test_tag_field_updater_entry_present(self):
        state = _make_state()
        args_list = build_utility_args(state)
        assert any("Tag Field Updater" in e[1].name for e in args_list)

    def test_tag_field_updater_carries_the_handshake(self):
        """Its Run Controls strip binds Start/End to these flags (U3)."""
        state = _make_state()
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "tag_field_updater")[2]

        assert args[:4] == ["/music", "--dry", "--no-start", "--no-end"]

    def test_tag_field_updater_auto_flags_follow_the_strip(self):
        state = _make_state(util_auto_start=True, util_auto_end=True)
        args_list = build_utility_args(state)
        args = next(e for e in args_list if e[1].id == "tag_field_updater")[2]

        assert args[2:4] == ["--start", "--end"]

    def test_tag_editor_entry_present(self):
        state = _make_state()
        args_list = build_utility_args(state)
        entry = next(e for e in args_list if e[1].id == "tag_editor")
        assert entry[2][:2] == ["/music", "--dry"]
        assert entry[2][-2:] == ["--no-clear-logs", "--no-parallel-run"]

    def test_stem_separator_emits_output_model_stems_and_device(self):
        state = _make_state()
        state.stem_separator_output_dir = _str_var("D:/stems")
        state.stem_separator_model = _str_var("htdemucs_ft")
        state.stem_separator_device = _str_var("cpu")
        state.stem_separator_bass = _bool_var(False)
        args_list = build_utility_args(state)
        entry = next(e for e in args_list if "Stem Separator" in e[1].name)
        args = entry[2]
        assert "D:/stems" == args[args.index("--output-dir") + 1]
        assert "htdemucs_ft" == args[args.index("--model") + 1]
        assert "cpu" == args[args.index("--device") + 1]
        # Only the ticked stems are requested, in model order.
        assert args[args.index("--stems") + 1] == "vocals,drums,other"
        assert "--no-mix" in args
        assert "--mix" not in args
        assert "--no-two-stem" in args
        assert "--two-stem" not in args

    def test_stem_separator_needs_an_output_directory(self):
        """A separation writes a new tree, so there is no safe default."""
        state = _make_state()
        args_list = build_utility_args(state)
        entry = next(e for e in args_list if "Stem Separator" in e[1].name)
        assert entry[2] == []
        assert "Stem output folder is required" in entry[2].reason

    def test_stem_separator_needs_one_stem(self):
        state = _make_state()
        state.stem_separator_output_dir = _str_var("D:/stems")
        for name in ("vocals", "drums", "bass", "other"):
            setattr(state, f"stem_separator_{name}", _bool_var(False))
        args_list = build_utility_args(state)
        entry = next(e for e in args_list if "Stem Separator" in e[1].name)
        assert entry[2] == []
        assert "At least one stem must be ticked" in entry[2].reason

    def test_stem_separator_mix_flag_when_enabled(self):
        state = _make_state()
        state.stem_separator_output_dir = _str_var("D:/stems")
        state.stem_separator_mix = _bool_var(True)
        args_list = build_utility_args(state)
        entry = next(e for e in args_list if "Stem Separator" in e[1].name)
        assert "--mix" in entry[2]
        assert "--no-mix" not in entry[2]

    def test_stem_separator_emits_output_format_depth_and_rate(self):
        state = _make_state()
        state.stem_separator_output_dir = _str_var("D:/stems")
        state.stem_separator_format = _str_var("flac")
        state.stem_separator_bit_depth = _str_var("24")
        state.stem_separator_sample_rate = _str_var("source")
        args_list = build_utility_args(state)
        entry = next(e for e in args_list if "Stem Separator" in e[1].name)
        args = entry[2]
        assert "flac" == args[args.index("--format") + 1]
        assert "24" == args[args.index("--bit-depth") + 1]
        assert "source" == args[args.index("--sample-rate") + 1]

    def test_stem_separator_six_stem_model_lists_all_six(self):
        state = _make_state()
        state.stem_separator_output_dir = _str_var("D:/stems")
        state.stem_separator_model = _str_var("htdemucs_6s")
        args_list = build_utility_args(state)
        entry = next(e for e in args_list if "Stem Separator" in e[1].name)
        args = entry[2]
        assert args[args.index("--stems") + 1] == (
            "vocals,drums,bass,other,guitar,piano"
        )
        assert "--model" in args and args[args.index("--model") + 1] == "htdemucs_6s"

    def test_stem_separator_four_stem_model_ignores_guitar_and_piano(self):
        state = _make_state()
        state.stem_separator_output_dir = _str_var("D:/stems")
        state.stem_separator_model = _str_var("htdemucs")
        for name in ("guitar", "piano"):
            setattr(state, f"stem_separator_{name}", _bool_var(False))
        args_list = build_utility_args(state)
        entry = next(e for e in args_list if "Stem Separator" in e[1].name)
        args = entry[2]
        assert args[args.index("--stems") + 1] == "vocals,drums,bass,other"

    def test_stem_separator_six_stem_model_needs_one_stem(self):
        state = _make_state()
        state.stem_separator_output_dir = _str_var("D:/stems")
        state.stem_separator_model = _str_var("htdemucs_6s")
        for name in ("vocals", "drums", "bass", "other", "guitar", "piano"):
            setattr(state, f"stem_separator_{name}", _bool_var(False))
        args_list = build_utility_args(state)
        entry = next(e for e in args_list if "Stem Separator" in e[1].name)
        assert entry[2] == []
        assert "At least one stem must be ticked" in entry[2].reason

    def test_stem_separator_two_stem_replaces_the_stem_list(self):
        state = _make_state()
        state.stem_separator_output_dir = _str_var("D:/stems")
        state.stem_separator_two_stem = _bool_var(True)
        for name in ("vocals", "drums", "bass", "other"):
            setattr(state, f"stem_separator_{name}", _bool_var(False))
        args_list = build_utility_args(state)
        entry = next(e for e in args_list if "Stem Separator" in e[1].name)
        args = entry[2]
        assert "--two-stem" in args
        assert "--no-two-stem" not in args
        assert "--stems" not in args


# ═════════════════════════════════════════════════════════════════════════════
# build_refinery_args
# ═════════════════════════════════════════════════════════════════════════════


class TestPluginDriverArgs:
    """A plugin tool is launched with the shared four-flag grammar.

    The driver cannot read a third-party tool's options, so the contract is the
    one every first-party builder starts with: the directory, the run mode and
    the auto-start/auto-end pair.  The empty list would be reported by the
    launch gate as an unconfigured module (D128), which is why this is pinned
    per flag rather than by count alone.
    """

    @staticmethod
    def _plugin_manifest() -> ToolManifest:
        from audio_suite_shared.tool_plugin import get_registry

        plugins = get_registry().plugins
        assert plugins, "no plugin registered, so this suite would be vacuous"
        return plugins[0]

    def test_utility_builder_emits_the_four_flags(self):
        from master_driver.runner.arg_builder import _build_utility_tool_args

        manifest = self._plugin_manifest()

        args = _build_utility_tool_args(
            manifest.id, "/music", "--live", "--start", "--no-end", None
        )

        assert args == ["/music", "--live", "--start", "--no-end"]

    def test_enrich_builder_emits_the_four_flags(self):
        from master_driver.runner.arg_builder import _build_enrich_tool_args

        manifest = self._plugin_manifest()

        args = _build_enrich_tool_args(
            manifest.id, "/music", "--dry", "--no-start", "--end", None
        )

        assert args == ["/music", "--dry", "--no-start", "--end"]

    def test_the_plugin_entry_carries_the_launcher_path(self):
        state = _make_state()
        manifest = self._plugin_manifest()

        entries = [
            entry for entry in build_utility_args(state) if entry[1].id == manifest.id
        ]

        assert entries, "the plugin has no entry in the utility argument list"
        _toggle, resolved, args = entries[0]
        assert resolved.plugin is True
        assert resolved.pyw_filename.endswith(".pyw")
        assert args, "a plugin entry must never arrive with an empty argument list"


class TestBuildRefineryArgs:
    def test_returns_single_entry_list(self):
        state = _make_state()
        config = _make_refinery_config()
        result = build_refinery_args(state, config)
        assert isinstance(result, list) and len(result) == 1

    def test_filename_is_audio_refinery_manifest(self):
        state = _make_state()
        _, manifest, _ = build_refinery_args(state, _make_refinery_config())[0]
        assert manifest.id == "audio_refinery"
        assert manifest.pyw_filename == "Audio_Refinery.pyw"

    def test_toggle_always_truthy(self, root):
        """The refinery toggle is always enabled (BooleanVar(value=True)).
        This constructs a genuine tkinter BooleanVar against the shared
        session root (see conftest.py), so get() returns real bool True."""
        state = _make_state()
        toggle, _, _ = build_refinery_args(state, _make_refinery_config())[0]
        assert toggle.get()  # truthy — always enabled

    def test_source_in_args(self):
        state = _make_state()
        state.refinery_source = _str_var("/source/music")
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--source" in args
        assert "/source/music" in args

    def test_stages_in_args(self):
        state = _make_state()
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--stages" in args

    # Changed in 2.9.0: Best Audio's argv, empty by default so every existing
    # argument list is byte-identical (contract rule A6).
    def test_best_audio_emits_nothing_when_it_is_off(self):
        state = _make_state()
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--auto-stage" not in args

    def test_best_audio_emits_each_stage_in_declared_order(self):
        state = _make_state()
        config = _make_refinery_config()
        config.auto_stages = ("eq", "trim")
        _, _, args = build_refinery_args(state, config)[0]
        positions = [i for i, token in enumerate(args) if token == "--auto-stage"]
        assert [args[i + 1] for i in positions] == ["trim", "eq"]

    def test_all_stages_when_all_enabled(self):
        state = _make_state()
        config = _make_refinery_config()
        _, _, args = build_refinery_args(state, config)[0]
        stage_idx = args.index("--stages")
        stages_str = args[stage_idx + 1]
        for stage in ("declick", "trim", "enhance", "normalise"):
            assert stage in stages_str

    def test_disabled_stages_excluded(self):
        state = _make_state()
        config = _make_refinery_config()
        config.enhance = False
        config.normalise = False
        _, _, args = build_refinery_args(state, config)[0]
        stage_idx = args.index("--stages")
        stages_str = args[stage_idx + 1]
        assert "enhance" not in stages_str
        assert "normalise" not in stages_str

    def test_reduce_noise_included_when_enabled(self):
        state = _make_state()
        config = _make_refinery_config()
        config.reduce_noise = True
        _, _, args = build_refinery_args(state, config)[0]
        stage_idx = args.index("--stages")
        stages_str = args[stage_idx + 1]
        assert "reduce_noise" in stages_str

    def test_reduce_noise_excluded_by_default(self):
        state = _make_state()
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        stage_idx = args.index("--stages")
        stages_str = args[stage_idx + 1]
        assert "reduce_noise" not in stages_str

    def test_the_neural_engine_reaches_the_child(self):
        """A neural run must not launch the child's spectral default (2.8.0)."""
        from noise_reduction.core.models import RNNOISE_ENGINE

        state = _make_state()
        config = _make_refinery_config()
        config.reduce_noise = True
        config.noise_reduction_params.reduce_broadband = True
        config.noise_reduction_params.broadband_engine = RNNOISE_ENGINE
        config.noise_reduction_params.neural_amount = 0.55

        _, _, args = build_refinery_args(state, config)[0]

        assert args[args.index("--broadband-engine") + 1] == "rnnoise"
        assert args[args.index("--denoise-amount") + 1] == "55"

    def test_a_spectral_run_emits_no_engine_flag(self):
        """The spectral argument list is unchanged, so existing runs stay put."""
        state = _make_state()
        config = _make_refinery_config()
        config.reduce_noise = True
        config.noise_reduction_params.reduce_broadband = True

        _, _, args = build_refinery_args(state, config)[0]

        assert "--broadband-engine" not in args
        assert "--denoise-amount" not in args

    def test_the_16_bit_opt_in_reaches_the_child(self):
        """A Driver run narrows the source its card showed as allowed."""
        from noise_reduction.core.models import RNNOISE_ENGINE

        state = _make_state()
        config = _make_refinery_config()
        config.reduce_noise = True
        config.noise_reduction_params.reduce_broadband = True
        config.noise_reduction_params.broadband_engine = RNNOISE_ENGINE
        config.noise_reduction_params.allow_16bit_output = True

        _, _, args = build_refinery_args(state, config)[0]

        assert "--allow-16bit-output" in args

    def test_dpdfnet_reaches_the_child_without_the_16_bit_opt_in(self):
        """DPDFNet keeps the source depth, so the RNNoise opt-in is not sent."""
        from noise_reduction.core.models import DPDFNET_ENGINE

        state = _make_state()
        config = _make_refinery_config()
        config.reduce_noise = True
        config.noise_reduction_params.reduce_broadband = True
        config.noise_reduction_params.broadband_engine = DPDFNET_ENGINE
        config.noise_reduction_params.neural_amount = 0.7
        config.noise_reduction_params.allow_16bit_output = True

        _, _, args = build_refinery_args(state, config)[0]

        assert args[args.index("--broadband-engine") + 1] == "dpdfnet"
        assert args[args.index("--denoise-amount") + 1] == "70"
        assert "--allow-16bit-output" not in args

    def test_the_hum_and_profile_modes_reach_the_child(self):
        """Auto is emitted as the flag; an override sends only its setting."""
        state = _make_state()
        config = _make_refinery_config()
        config.reduce_noise = True
        config.noise_reduction_params.reduce_hum = True
        config.noise_reduction_params.reduce_broadband = True

        _, _, args = build_refinery_args(state, config)[0]
        assert "--hum-auto" in args
        assert "--profile-auto" in args
        assert "--hum-frequency" not in args
        assert "--noise-start" not in args

        config.noise_reduction_params.hum_auto = False
        config.noise_reduction_params.hum_frequency = 50
        config.noise_reduction_params.profile_auto = False
        config.noise_reduction_params.noise_start_ms = 250
        config.noise_reduction_params.noise_end_ms = 750

        _, _, args = build_refinery_args(state, config)[0]
        assert args[args.index("--hum-frequency") + 1] == "50"
        assert args[args.index("--noise-start") + 1] == "250"
        assert args[args.index("--noise-end") + 1] == "750"
        assert "--hum-auto" not in args
        assert "--profile-auto" not in args

    def test_eq_bands_reach_the_child_when_the_stage_is_on(self):
        """F-S1: the rack crosses as repeatable --eq-band flags, in order."""
        from audio_suite_shared.dsp_eq import EqBand, EqSettings

        state = _make_state()
        config = _make_refinery_config()
        config.eq = True
        config.eq_params = EqSettings(
            bands=(EqBand("peaking", 1000.0, 3.0, 1.0), EqBand("highpass", 40.0))
        )

        _, _, args = build_refinery_args(state, config)[0]

        assert args.count("--eq-band") == 2
        assert args[args.index("--eq-band") + 1] == "peaking,1000,3,1"
        assert "eq" in args[args.index("--stages") + 1]

    def test_a_default_config_sends_no_eq_flags(self):
        """The new stage must not change any existing run's argument list."""
        state = _make_state()
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]

        assert "--eq-band" not in args
        assert "eq" not in args[args.index("--stages") + 1].split(",")

    def test_noise_reduction_flags_in_args(self):
        state = _make_state()
        config = _make_refinery_config()
        config.noise_reduction_params.reduce_hum = True
        config.noise_reduction_params.reduce_broadband = True
        # Changed in 2.8.0: detection is the default, so a card that names a
        # frequency and a region is the override the child must be told about.
        config.noise_reduction_params.hum_auto = False
        config.noise_reduction_params.profile_auto = False
        config.noise_reduction_params.hum_frequency = 50
        config.noise_reduction_params.hum_harmonics = 4
        config.noise_reduction_params.hum_quality = 45.0
        config.noise_reduction_params.noise_start_ms = 100
        config.noise_reduction_params.noise_end_ms = 900
        config.noise_reduction_params.gate_threshold_db = 6.0
        _, _, args = build_refinery_args(state, config)[0]
        assert "--reduce-hum" in args
        assert "--reduce-broadband" in args
        assert "50" in args[args.index("--hum-frequency") + 1]
        assert "4" in args[args.index("--hum-harmonics") + 1]
        assert "45.0" in args[args.index("--hum-quality") + 1]
        assert "100" in args[args.index("--noise-start") + 1]
        assert "900" in args[args.index("--noise-end") + 1]
        assert "6.0" in args[args.index("--gate-threshold") + 1]

    def test_noise_reduction_off_by_default_no_flags(self):
        state = _make_state()
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--reduce-hum" not in args
        assert "--reduce-broadband" not in args

    def test_all_toggles_off_emits_empty_stages(self):
        """All six stage toggles off => ``--stages`` is empty (M13).

        Positive contract replacing ``test_all_stages_default_when_none_enabled``,
        which asserted the silent fallback and so pinned the defect: a user
        who turned every stage off had the full default chain silently
        re-enabled. ``launch_refinery`` blocks an all-off run before the args
        are built, so the child never receives the empty list from the driver.
        """
        state = _make_state()
        config = _make_refinery_config()
        config.declick = config.trim = config.enhance = config.normalise = False
        config.reduce_noise = False
        config.eq = False
        config.dynamics = False
        _, _, args = build_refinery_args(state, config)[0]
        stage_idx = args.index("--stages")
        assert args[stage_idx + 1] == ""

    def test_refinery_stage_source_matches_stage_config_toggles(self):
        """``REFINERY_STAGES`` is the single stage list (M12a drift guard).

        Every entry pairs a real boolean ``StageConfig`` field with the
        ``--stages`` name the audio_refinery CLI recognises (field == name),
        and the set covers all six stages — ``reduce_noise`` is the one the
        Refine tab's select-all missed before the fix, and ``eq`` is the
        parametric stage added in 2.7.0 (F-S1).
        """
        from audio_refinery.core.models import StageConfig

        cfg = StageConfig()
        for field, name in REFINERY_STAGES:
            assert field == name, (field, name)
            assert isinstance(getattr(cfg, field, None), bool)
        assert {name for _, name in REFINERY_STAGES} == {
            "declick",
            "trim",
            "enhance",
            "normalise",
            "reduce_noise",
            "eq",
            "dynamics",
        }

    def test_refinery_clear_logs_flag_follows_refine_tab_var(self):
        """The clear-logs flag tracks the Refine tab's binding (M12b).

        Pre-fix the flag read ``util_clear_logs_var``, so the child's inert
        Run Controls panel displayed the *Utility* tab's Clear Logs state.
        """
        state = _make_state()
        state.clear_logs_var = _bool_var(True)
        state.util_clear_logs_var = _bool_var(False)
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--clear-logs" in args
        assert "--no-clear-logs" not in args

        state = _make_state()
        state.clear_logs_var = _bool_var(False)
        state.util_clear_logs_var = _bool_var(True)
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--no-clear-logs" in args
        assert "--clear-logs" not in args

    def test_refinery_args_never_emit_parallel_display_flags(self):
        """No parallel display flag is emitted for Refinery (C5 decision).

        The Refine tab hides its Parallel checkbox, so emitting a state the
        user cannot see or change is dishonest in both directions; the child
        keeps its own default.
        """
        for parallel in (False, True):
            state = _make_state()
            state.parallel_var = _bool_var(parallel)
            _, _, args = build_refinery_args(state, _make_refinery_config())[0]
            assert "--parallel-run" not in args, args
            assert "--no-parallel-run" not in args, args

    def test_target_lufs_in_args(self):
        state = _make_state()
        config = _make_refinery_config()
        config.normalise_params.target_lufs = -23.0
        _, _, args = build_refinery_args(state, config)[0]
        assert "--target-lufs" in args
        assert "-23.0" in args

    def test_dry_flag_when_global_dry(self):
        state = _make_state(global_mode="Dry Run")
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--dry" in args

    def test_no_dry_flag_when_live(self):
        state = _make_state(global_mode="Live Update")
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--dry" not in args

    def test_output_dir_in_args_when_set(self):
        state = _make_state()
        state.refinery_output = _str_var("/output")
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--output" in args
        assert "/output" in args

    def test_no_output_dir_when_empty(self):
        state = _make_state()
        state.refinery_output = _str_var("")
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--output" not in args

    def test_preset_in_args(self):
        state = _make_state()
        config = _make_refinery_config()
        config.enhance_params.preset = "Gentle"
        _, _, args = build_refinery_args(state, config)[0]
        assert "--preset" in args
        assert "Gentle" in args

    def test_tolerance_in_args(self):
        state = _make_state()
        config = _make_refinery_config()
        config.normalise_params.tolerance = 2.0
        _, _, args = build_refinery_args(state, config)[0]
        assert "--tolerance" in args
        assert "2.0" in args

    def test_sensitivity_in_args(self):
        state = _make_state()
        config = _make_refinery_config()
        config.declick_params.sensitivity = 0.8
        _, _, args = build_refinery_args(state, config)[0]
        assert "--sensitivity" in args
        assert "0.8" in args

    def test_width_in_args(self):
        state = _make_state()
        config = _make_refinery_config()
        config.declick_params.max_width_ms = 5
        _, _, args = build_refinery_args(state, config)[0]
        assert "--width" in args
        assert "5" in args

    def test_threshold_in_args(self):
        state = _make_state()
        config = _make_refinery_config()
        config.trim_params.threshold = -60.0
        _, _, args = build_refinery_args(state, config)[0]
        assert "--threshold" in args
        assert "-60.0" in args

    def test_fade_flag_when_apply_fade_true(self):
        state = _make_state()
        config = _make_refinery_config()
        config.trim_params.apply_fade = True
        config.trim_params.fade_in_ms = 300
        config.trim_params.fade_out_ms = 800
        _, _, args = build_refinery_args(state, config)[0]
        assert "--fade" in args
        assert "300" == args[args.index("--fade-in") + 1]
        assert "800" == args[args.index("--fade-out") + 1]

    def test_no_fade_flag_when_apply_fade_false(self):
        state = _make_state()
        config = _make_refinery_config()
        config.trim_params.apply_fade = False
        _, _, args = build_refinery_args(state, config)[0]
        assert "--fade" not in args

    # Changed in 2.5.0: the exact trim flags are emitted only in exact mode, so a
    # silence-trim run's argument list is unchanged (F-E3).
    def test_exact_trim_flags_in_args(self):
        """An exact range reaches the child, which is what makes the panel's
        exact mode a run and not just a stored field (F-E3)."""
        state = _make_state()
        config = _make_refinery_config()
        config.trim_params.mode = "exact"
        config.trim_params.start_ms = 250
        config.trim_params.end_ms = 750
        config.trim_params.copy_mode = True
        _, _, args = build_refinery_args(state, config)[0]
        assert args[args.index("--trim-mode") + 1] == "exact"
        assert args[args.index("--trim-start") + 1] == "250"
        assert args[args.index("--trim-end") + 1] == "750"
        assert "--trim-copy" in args

    def test_silence_mode_emits_no_exact_trim_flags(self):
        """A silence-trim run's argument list is unchanged by F-E3."""
        state = _make_state()
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--trim-mode" not in args
        assert "--trim-start" not in args
        assert "--trim-copy" not in args

    def test_auto_start_flag_when_refinery_auto_start_true(self):
        state = _make_state()
        state.refinery_auto_start = _bool_var(True)
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--auto-start" in args

    def test_auto_start_flag_when_refinery_auto_start_false(self):
        state = _make_state()
        state.refinery_auto_start = _bool_var(False)
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--auto-start" not in args

    def test_auto_end_flag_when_refinery_auto_end_true(self):
        state = _make_state()
        state.refinery_auto_end = _bool_var(True)
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--auto-end" in args

    def test_auto_end_flag_when_refinery_auto_end_false(self):
        state = _make_state()
        state.refinery_auto_end = _bool_var(False)
        _, _, args = build_refinery_args(state, _make_refinery_config())[0]
        assert "--auto-end" not in args


# ═════════════════════════════════════════════════════════════════════════════
# _clear_logs
# ═════════════════════════════════════════════════════════════════════════════


class TestClearLogs:
    def test_deletes_txt_files(self, tmp_path):
        (tmp_path / "run.txt").write_text("log")
        (tmp_path / "other.txt").write_text("log2")
        _clear_logs(str(tmp_path))
        assert not (tmp_path / "run.txt").exists()
        assert not (tmp_path / "other.txt").exists()

    def test_preserves_non_txt_files(self, tmp_path):
        (tmp_path / "track.mp3").write_bytes(b"x")
        (tmp_path / "cover.jpg").write_bytes(b"x")
        _clear_logs(str(tmp_path))
        assert (tmp_path / "track.mp3").exists()
        assert (tmp_path / "cover.jpg").exists()

    def test_nonexistent_dir_calls_on_error(self, tmp_path):
        errors = []
        _clear_logs(str(tmp_path / "missing"), on_error=lambda t, m: errors.append(m))
        assert len(errors) == 1

    def test_empty_directory_no_error(self, tmp_path):
        errors = []
        _clear_logs(str(tmp_path), on_error=lambda t, m: errors.append(m))
        assert len(errors) == 0

    def test_permission_error_calls_on_error(self, tmp_path):
        f = tmp_path / "locked.txt"
        f.write_text("x")
        errors = []
        with patch("os.remove", side_effect=PermissionError("locked")):
            _clear_logs(str(tmp_path), on_error=lambda t, m: errors.append(m))
        assert len(errors) == 1

    def test_non_permission_oserror_calls_on_error(self, tmp_path):
        """A generic OSError (not a PermissionError subclass) must be caught
        by the fallback handler and reported."""
        f = tmp_path / "locked.txt"
        f.write_text("x")
        errors = []
        with patch("os.remove", side_effect=OSError("disk error")):
            _clear_logs(str(tmp_path), on_error=lambda t, m: errors.append(m))
        assert len(errors) == 1


# ═════════════════════════════════════════════════════════════════════════════
# _suite_root
# ═════════════════════════════════════════════════════════════════════════════


class TestSuiteRoot:
    def test_returns_string(self):
        assert isinstance(_suite_root(), str)

    def test_path_exists(self):
        assert os.path.isdir(_suite_root())

    def test_path_is_absolute(self):
        assert os.path.isabs(_suite_root())

    def test_master_driver_is_child_of_root(self):
        root = _suite_root()
        expected_child = os.path.join(root, "master_driver")
        assert os.path.isdir(expected_child)


# ═════════════════════════════════════════════════════════════════════════════
# run_modules
# ═════════════════════════════════════════════════════════════════════════════


@pytest.fixture()
def no_retry_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the retry sleep a no-op.

    These tests assert *what* a failed step reports, not how long the
    production backoff waits; the default 1 s + 2 s + 3 s per failed step cost
    the suite ~26 s of pure waiting.  ``sleep`` is patched where
    ``retry_with_backoff`` looks it up.
    """
    monkeypatch.setattr(
        "audio_suite_shared.error_recovery.time.sleep", lambda _seconds: None
    )


class TestRunModules:
    def _toggle(self, value):
        t = MagicMock()
        t.get.return_value = value
        return t

    def test_calls_on_start(self, tmp_path):
        on_start = MagicMock()
        run_modules([], False, str(tmp_path), on_start, lambda n: None)
        on_start.assert_called_once()

    def test_calls_on_complete_with_zero_when_empty(self, tmp_path):
        results = []
        run_modules([], False, str(tmp_path), lambda: None, results.append)
        assert results == [0]

    def test_disabled_toggle_skipped(self, tmp_path):
        results = []
        specs = [(self._toggle(False), _make_manifest("inactive"), [])]
        run_modules(specs, False, str(tmp_path), lambda: None, results.append)
        assert results == [0]

    def test_missing_script_not_counted(self, tmp_path):
        results = []
        ghost = tmp_path / "ghost.pyw"
        specs = [(self._toggle(True), _manifest_from_script(ghost), [])]
        run_modules(specs, False, str(tmp_path), lambda: None, results.append)
        assert results == [0]

    def test_valid_script_counted(self, tmp_path):
        script = tmp_path / "tool.pyw"
        script.write_text("pass")
        results = []
        mock_result = MagicMock()
        mock_result.returncode = 0
        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            return_value=mock_result,
        ):
            run_modules(
                [(self._toggle(True), _manifest_from_script(script), [])],
                False,
                str(tmp_path),
                lambda: None,
                results.append,
            )
        assert results == [1]

    def test_clear_logs_called_when_enabled(self, tmp_path):
        (tmp_path / "log.txt").write_text("x")
        run_modules([], True, str(tmp_path), lambda: None, lambda n: None)
        assert not (tmp_path / "log.txt").exists()

    def test_clear_logs_not_called_when_disabled(self, tmp_path):
        (tmp_path / "log.txt").write_text("x")
        run_modules([], False, str(tmp_path), lambda: None, lambda n: None)
        assert (tmp_path / "log.txt").exists()

    def test_security_error_not_counted(self, tmp_path):
        from audio_suite_shared.secure_subprocess import SubprocessSecurityError

        script = tmp_path / "tool.pyw"
        script.write_text("pass")
        results = []
        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            side_effect=SubprocessSecurityError("blocked"),
        ):
            run_modules(
                [(self._toggle(True), _manifest_from_script(script), [])],
                False,
                str(tmp_path),
                lambda: None,
                results.append,
            )
        assert results == [0]

    def test_security_error_with_on_error(self, tmp_path):
        """A SubprocessSecurityError must also fire the Security Error
        dialog when an on_error callback is registered."""
        from audio_suite_shared.secure_subprocess import SubprocessSecurityError

        script = tmp_path / "tool.pyw"
        script.write_text("pass")
        errors = []
        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            side_effect=SubprocessSecurityError("blocked"),
        ):
            run_modules(
                [(self._toggle(True), _manifest_from_script(script), [])],
                False,
                str(tmp_path),
                lambda: None,
                lambda n: None,
                on_error=lambda t, m: errors.append((t, m)),
            )
        assert errors and errors[0][0] == "Module Error"

    def test_nonzero_returncode_calls_on_error(self, tmp_path):
        script = tmp_path / "tool.pyw"
        script.write_text("pass")
        errors = []
        mock_result = MagicMock()
        mock_result.returncode = 1
        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            return_value=mock_result,
        ):
            run_modules(
                [(self._toggle(True), _manifest_from_script(script), [])],
                False,
                str(tmp_path),
                lambda: None,
                lambda n: None,
                on_error=lambda t, m: errors.append(m),
            )
        assert len(errors) == 1

    def test_called_process_error_during_run_calls_on_error(self, tmp_path):
        """Regression: a CalledProcessError from the subprocess layer must be
        converted into an on_error dialog instead of crashing the worker thread
        and leaving the Run button stuck on PROCESSING."""
        script = tmp_path / "tool.pyw"
        script.write_text("pass")
        errors = []
        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            side_effect=subprocess.CalledProcessError(1, ["cmd"]),
        ):
            run_modules(
                [(self._toggle(True), _manifest_from_script(script), [])],
                False,
                str(tmp_path),
                lambda: None,
                lambda n: None,
                on_error=lambda t, m: errors.append(m),
            )
        assert len(errors) == 1

    def test_batch_continues_after_called_process_error(self, tmp_path):
        """A module that raises CalledProcessError must not abort the batch:
        the following module still runs and on_complete still fires."""
        script1 = tmp_path / "tool1.pyw"
        script2 = tmp_path / "tool2.pyw"
        script1.write_text("pass")
        script2.write_text("pass")

        calls = {"n": 0}

        def _flaky_first(*args, **kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                raise subprocess.CalledProcessError(1, ["cmd"])
            result = MagicMock()
            result.returncode = 0
            return result

        completed = []
        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            side_effect=_flaky_first,
        ):
            run_modules(
                [
                    (self._toggle(True), _manifest_from_script(script1), []),
                    (self._toggle(True), _manifest_from_script(script2), []),
                ],
                False,
                str(tmp_path),
                lambda: None,
                completed.append,
            )
        assert completed == [1]

    def test_permission_error_during_run_calls_on_error(
        self, tmp_path, no_retry_backoff
    ):
        script = tmp_path / "tool.pyw"
        script.write_text("pass")
        errors = []
        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            side_effect=PermissionError("access denied"),
        ):
            run_modules(
                [(self._toggle(True), _manifest_from_script(script), [])],
                False,
                str(tmp_path),
                lambda: None,
                lambda n: None,
                on_error=lambda t, m: errors.append(m),
            )
        assert len(errors) == 1

    def test_oserror_during_run_calls_on_error(self, tmp_path, no_retry_backoff):
        script = tmp_path / "tool.pyw"
        script.write_text("pass")
        errors = []
        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            side_effect=OSError("disk error"),
        ):
            run_modules(
                [(self._toggle(True), _manifest_from_script(script), [])],
                False,
                str(tmp_path),
                lambda: None,
                lambda n: None,
                on_error=lambda t, m: errors.append(m),
            )
        assert len(errors) == 1

    def test_multiple_modules_counted_correctly(self, tmp_path):
        script1 = tmp_path / "tool1.pyw"
        script2 = tmp_path / "tool2.pyw"
        script1.write_text("pass")
        script2.write_text("pass")
        results = []
        mock_result = MagicMock()
        mock_result.returncode = 0
        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            return_value=mock_result,
        ):
            run_modules(
                [
                    (self._toggle(True), _manifest_from_script(script1), []),
                    (
                        self._toggle(False),
                        _manifest_from_script(script2),
                        [],
                    ),  # disabled
                    (self._toggle(True), _manifest_from_script(script1), []),
                ],
                False,
                str(tmp_path),
                lambda: None,
                results.append,
            )
        assert results == [2]

    def test_toolmanifest_spec_direct(self, tmp_path):
        """A ToolManifest instance as the spec must be accepted directly
        (no sentinel mapping) and run as a blocking subprocess."""
        script = tmp_path / "bpm.pyw"
        script.write_text("pass")
        manifest = _make_manifest("bpm", standalone=False)
        results = []
        mock_result = MagicMock()
        mock_result.returncode = 0
        with (
            patch(
                "master_driver.runner.module_runner._suite_root",
                return_value=str(tmp_path),
            ),
            patch(
                "master_driver.batch_orchestrator.run_python_script",
                return_value=mock_result,
            ),
        ):
            run_modules(
                [(self._toggle(True), manifest, [])],
                False,
                str(tmp_path),
                lambda: None,
                results.append,
            )
        assert results == [1]

    def test_invalid_spec_calls_on_error(self, tmp_path):
        """A spec that is neither a ToolManifest nor a str must trigger the
        Plugin Error path and be skipped."""
        errors = []
        results = []
        run_modules(
            [(self._toggle(True), 12345, [])],
            False,
            str(tmp_path),
            lambda: None,
            results.append,
            on_error=lambda t, m: errors.append((t, m)),
        )
        assert results == [0]
        assert errors and errors[0][0] == "Plugin Error"
        assert "Invalid module spec" in errors[0][1]

    def test_missing_script_with_on_error(self, tmp_path):
        """A missing script with an on_error callback must fire
        'Module Not Found' (not just silently skip)."""
        errors = []
        results = []
        manifest = ToolManifest(
            id="ghost",
            name="Ghost",
            category="",
            pyw_filename="ghost.pyw",
            description="",
        )
        run_modules(
            [(self._toggle(True), manifest, [])],
            False,
            str(tmp_path),
            lambda: None,
            results.append,
            on_error=lambda t, m: errors.append((t, m)),
        )
        assert results == [0]
        assert errors and errors[0][0] == "Module Not Found"

    def test_standalone_failure_appends_failed_steps(self, tmp_path):
        """When a standalone launch returns a non-zero exit code, the tool
        must be recorded in failed_steps on the final progress event."""
        script = tmp_path / "CD_Ripper.pyw"
        script.write_text("pass")
        manifest = _make_manifest("CD_Ripper", standalone=True)
        mock_proc = MagicMock()
        mock_proc.wait.return_value = None
        mock_proc.returncode = 2
        captured: list = []
        with (
            patch(
                "master_driver.runner.module_runner._suite_root",
                return_value=str(tmp_path),
            ),
            patch(
                "master_driver.batch_orchestrator.start_python_script",
                return_value=mock_proc,
            ),
        ):
            run_modules(
                [(self._toggle(True), manifest, [])],
                False,
                str(tmp_path),
                lambda: None,
                lambda n: None,
                progress_callback=captured.append,
            )
        if captured:
            assert "CD_Ripper" in captured[-1].failed_steps

    def test_standalone_missing_script_fails(self, tmp_path):
        """A standalone manifest whose script file is absent must reach the
        Module Not Found error (not be counted as executed)."""
        manifest = _make_manifest("CD_Ripper", standalone=True)
        errors = []
        results = []
        with patch(
            "master_driver.runner.module_runner._suite_root",
            return_value=str(tmp_path),
        ):
            run_modules(
                [(self._toggle(True), manifest, [])],
                False,
                str(tmp_path),
                lambda: None,
                results.append,
                progress_callback=lambda *_: None,
                on_error=lambda t, m: errors.append(t),
            )
        assert results == [0]
        assert "Module Not Found" in errors

    def test_standalone_failure_names_the_exit_code(self, tmp_path):
        """A standalone launcher that exits non-zero reports its code.

        The launcher's own traceback goes to a stdout/stderr the driver never
        shows, so the code is the only evidence a user or a bug report can
        carry. The message used to be a bare "Module failed: <name>", which is
        how the broken example-plugin launcher shipped (PLAN D135).
        """
        script = tmp_path / "example_tool.pyw"
        script.write_text("pass")
        manifest = _make_manifest("example_tool", standalone=True)
        mock_proc = MagicMock()
        mock_proc.wait.return_value = None
        mock_proc.returncode = 3
        errors: list[tuple[str, str]] = []
        with (
            patch(
                "master_driver.runner.module_runner._suite_root",
                return_value=str(tmp_path),
            ),
            patch(
                "master_driver.batch_orchestrator.start_python_script",
                return_value=mock_proc,
            ),
        ):
            run_modules(
                [(self._toggle(True), manifest, [])],
                False,
                str(tmp_path),
                lambda: None,
                lambda n: None,
                on_error=lambda t, m: errors.append((t, m)),
            )
        assert errors and errors[0][0] == "Module Error"
        assert "(exit code 3)" in errors[0][1], errors

    def test_parallel_routes_through_orchestrator(self, tmp_path):
        """In parallel mode, module_runner must hand off to the
        BatchOrchestrator and report every failed step via on_error."""
        script1 = tmp_path / "bpm.pyw"
        script2 = tmp_path / "key.pyw"
        script1.write_text("pass")
        script2.write_text("pass")
        results = []
        errors = []
        captured: list = []

        calls = {"n": 0}

        def _flaky(*args, **kwargs):
            calls["n"] += 1
            r = MagicMock()
            r.returncode = 1 if calls["n"] == 2 else 0
            return r

        with (
            patch(
                "master_driver.runner.module_runner._suite_root",
                return_value=str(tmp_path),
            ),
            patch(
                "master_driver.batch_orchestrator.run_python_script",
                side_effect=_flaky,
            ),
        ):
            run_modules(
                [
                    (self._toggle(True), _make_manifest("bpm", standalone=False), []),
                    (self._toggle(True), _make_manifest("key", standalone=False), []),
                ],
                False,
                str(tmp_path),
                lambda: None,
                results.append,
                on_error=lambda t, m: errors.append((t, m)),
                progress_callback=captured.append,
                parallel=True,
                max_workers=2,
            )
        assert results == [1]
        assert any(t == "Module Error" for t, _ in errors)
        assert captured


# ═════════════════════════════════════════════════════════════════════════════
# run_modules — progress callback integration
# ═════════════════════════════════════════════════════════════════════════════


class TestRunModulesProgress:
    """run_modules with a progress_callback must emit BatchProgress events
    with correct step counts and timing."""

    def _toggle(self, value):
        t = MagicMock()
        t.get.return_value = value
        return t

    def test_failure_dialog_names_why_the_launcher_refused(self, tmp_path):
        """A step that exits 1 must show the reason, not only the code.

        The launcher writes its message to a stderr the driver never shows,
        so the recorded reason is what makes the dialog actionable — here it
        names the source folder that no longer exists (D-22).
        """
        script = tmp_path / "Library_Stats.pyw"
        script.write_text("pass")
        manifest = _manifest_from_script(script)
        errors: list[tuple[str, str]] = []

        def _refuse(*_args, **_kwargs):
            record_launch_failure(
                str(script),
                "Library Statistics: Folder path does not exist: D:/gone",
            )
            return subprocess.CompletedProcess(
                args=[], returncode=1, stdout="", stderr=""
            )

        with patch(
            "master_driver.batch_orchestrator.run_python_script", side_effect=_refuse
        ):
            run_modules(
                [(self._toggle(True), manifest, [])],
                False,
                str(tmp_path),
                lambda: None,
                lambda n: None,
                on_error=lambda t, m: errors.append((t, m)),
            )

        assert errors and errors[0][0] == "Module Error"
        assert "(exit code 1)" in errors[0][1]
        assert "Folder path does not exist: D:/gone" in errors[0][1]

    def test_progress_callback_fires_during_run(self, tmp_path):
        script = tmp_path / "tool.pyw"
        script.write_text("pass")
        captured: list = []
        mock_result = MagicMock()
        mock_result.returncode = 0
        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            return_value=mock_result,
        ):
            run_modules(
                [(self._toggle(True), _manifest_from_script(script), [])],
                False,
                str(tmp_path),
                lambda: None,
                lambda n: None,
                progress_callback=captured.append,
            )
        assert len(captured) >= 1

    def test_progress_tracks_completed_steps(self, tmp_path):
        script1 = tmp_path / "tool1.pyw"
        script2 = tmp_path / "tool2.pyw"
        script1.write_text("pass")
        script2.write_text("pass")
        captured: list = []
        mock_result = MagicMock()
        mock_result.returncode = 0
        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            return_value=mock_result,
        ):
            run_modules(
                [
                    (self._toggle(True), _manifest_from_script(script1), []),
                    (self._toggle(True), _manifest_from_script(script2), []),
                ],
                False,
                str(tmp_path),
                lambda: None,
                lambda n: None,
                progress_callback=captured.append,
            )
        if captured:
            assert captured[-1].completed_steps == 2

    def test_progress_reports_failed_steps(self, tmp_path):
        script = tmp_path / "tool.pyw"
        script.write_text("pass")
        captured: list = []
        mock_result = MagicMock()
        mock_result.returncode = 1
        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            return_value=mock_result,
        ):
            run_modules(
                [(self._toggle(True), _manifest_from_script(script), [])],
                False,
                str(tmp_path),
                lambda: None,
                lambda n: None,
                progress_callback=captured.append,
            )
        if captured:
            has_failed = any(c.failed_steps for c in captured)
            assert has_failed

    def test_missing_module_is_reported_failed_not_completed(self, tmp_path):
        """A spec whose .pyw is absent must be shown as 'failed'.

        Positive contract, keyed off the emitted status line: the not-found
        step appears in ``failed_steps`` and its status line reads 'failed'.
        Pre-fix it appeared in neither, so the index-based mapping in
        ``_emit_progress`` fell through to ``i < completed_steps`` and printed
        'completed' for a module that never ran.
        """
        ghost = tmp_path / "ghost.pyw"
        real = tmp_path / "real.pyw"
        real.write_text("pass")
        captured: list = []
        on_error = MagicMock()
        mock_result = MagicMock()
        mock_result.returncode = 0

        def _run_side_effect(script_path: str, *_a: object, **_kw: object) -> MagicMock:
            if not os.path.exists(script_path):
                raise FileNotFoundError(f"Script not found: {script_path}")
            return mock_result

        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            side_effect=_run_side_effect,
        ):
            run_modules(
                [
                    (self._toggle(True), _manifest_from_script(ghost), []),
                    (self._toggle(True), _manifest_from_script(real), []),
                ],
                False,
                str(tmp_path),
                lambda: None,
                lambda n: None,
                progress_callback=captured.append,
                on_error=on_error,
            )
        on_error.assert_called_once()

        assert captured, "no progress callback fired - the test would prove nothing"

        ghost_key = "ghost"
        ghost_lines = [
            p for p in captured if any(t == ghost_key for t, _, _ in p.steps)
        ]
        assert ghost_lines, f"ghost step never appeared in progress: {captured}"

        ghost_status = dict((t, s) for t, _n, s in ghost_lines[-1].steps)[ghost_key]
        assert ghost_status == "failed"

        # The found sibling still executes normally (M8 must not disturb it).
        assert captured[-1].completed_steps == 1

    def test_missing_module_does_not_shift_its_siblings_status(self, tmp_path):
        """A not-found step must never be shown as 'completed'.

        Pre-fix, `executed` did not advance for the ghost, so once the *sibling*
        finished, the index-based mapping (`i < completed_steps`) painted the
        ghost green. The sibling's own rendering is a separate pre-existing
        quirk of that index mapping and is deliberately not asserted here.
        """
        ghost = tmp_path / "ghost.pyw"
        real = tmp_path / "real.pyw"
        real.write_text("pass")
        captured: list = []

        def _run_side_effect(script_path: str, *_a: object, **_kw: object) -> MagicMock:
            if not os.path.exists(script_path):
                raise FileNotFoundError(f"Script not found: {script_path}")
            return MagicMock(returncode=0)

        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            side_effect=_run_side_effect,
        ):
            run_modules(
                [
                    (self._toggle(True), _manifest_from_script(ghost), []),
                    (self._toggle(True), _manifest_from_script(real), []),
                ],
                False,
                str(tmp_path),
                lambda: None,
                lambda n: None,
                progress_callback=captured.append,
                on_error=MagicMock(),
            )
        ghost_key = "ghost"
        ghost_statuses = [
            dict((t, s) for t, _n, s in p.steps).get(ghost_key) for p in captured
        ]
        assert "completed" not in ghost_statuses, ghost_statuses
        assert ghost_statuses[-1] == "failed"
        assert "ghost" in captured[-1].failed_steps

    def test_missing_module_status_line_fires_when_no_other_step_runs(self, tmp_path):
        """The not-found branch emits its own progress event (no successor).

        Guards the `continue`-only path: with nothing else in the batch there
        is no later ``_emit_progress`` that could surface the failure.
        """
        ghost = tmp_path / "ghost.pyw"
        captured: list = []
        run_modules(
            [(self._toggle(True), _manifest_from_script(ghost), [])],
            False,
            str(tmp_path),
            lambda: None,
            lambda n: None,
            progress_callback=captured.append,
            on_error=MagicMock(),
        )
        assert len(captured) == 2, captured
        assert captured[-1].steps == [("ghost", "ghost", "failed")]
        assert captured[-1].failed_steps == ["ghost"]


# ═════════════════════════════════════════════════════════════════════════════
# _driver_display_flags (Clear Logs / Parallel mirroring)
# ═════════════════════════════════════════════════════════════════════════════


class TestDriverDisplayFlags:
    """Every child receives display-only flags for the driver-only
    Clear Logs / Parallel options so its Run Controls panel mirrors
    exactly what was chosen in the Master Driver."""

    def test_enrich_defaults_append_negative_flags(self):
        state = _make_state()
        for _, _, args in build_enrich_args(state):
            assert "--no-clear-logs" in args
            assert "--no-parallel-run" in args

    def test_enrich_ticked_options_append_positive_flags(self):
        state = _make_state()
        state.clear_logs_var = _bool_var(True)
        state.parallel_var = _bool_var(True)
        for _, _, args in build_enrich_args(state):
            assert "--clear-logs" in args
            assert "--parallel-run" in args

    def test_utility_mirrors_util_clear_logs_and_shared_parallel(self):
        state = _make_state()
        state.util_clear_logs_var = _bool_var(True)
        state.parallel_var = _bool_var(True)
        converter_entry = next(
            e for e in build_utility_args(state) if "Converter" in e[1].name
        )
        assert "--clear-logs" in converter_entry[2]
        assert "--parallel-run" in converter_entry[2]

    def test_bpm_keeps_own_worker_parallel_flag_distinct(self):
        """BPM's tool-specific --parallel must not collide with the
        driver's --parallel-run display flag."""
        state = _make_state()
        state.bpm_parallel = _bool_var(True)
        state.parallel_var = _bool_var(True)
        bpm_entry = next(e for e in build_enrich_args(state) if "BPM" in e[1].name)
        assert "--parallel" in bpm_entry[2]
        assert "--no-clear-logs" in bpm_entry[2]
        assert "--parallel-run" in bpm_entry[2]
        assert bpm_entry[2].count("--parallel") == 1

    def test_display_flags_are_last_tokens(self):
        """Flags are appended so positional parsers stay stable."""
        state = _make_state()
        rg_entry = next(
            e for e in build_enrich_args(state) if "ReplayGain" in e[1].name
        )
        assert rg_entry[2][-2:] == ["--no-clear-logs", "--no-parallel-run"]


# ═════════════════════════════════════════════════════════════════════════════
# F1 — batch engine consolidation
# ═════════════════════════════════════════════════════════════════════════════


class TestBatchEngineConsolidation:
    """F1: one engine for _launch_standalone; both modes use BatchOrchestrator."""

    def test_launch_standalone_is_shared(self):
        """module_runner must not define its own _launch_standalone —
        it imports the single authoritative version from batch_orchestrator."""
        import master_driver.runner.module_runner as mod
        from master_driver.batch_orchestrator import (
            _launch_standalone as orch_fn,
        )

        assert hasattr(mod, "_launch_standalone"), (
            "module_runner must re-export _launch_standalone from batch_orchestrator"
        )
        assert mod._launch_standalone is orch_fn

    def test_module_runner_has_no_private_emit_progress(self):
        """module_runner must not carry its own _emit_progress — the
        orchestrator's BatchOrchestrator._emit_progress is the sole
        implementation (sequential mode delegates to the orchestrator)."""
        import master_driver.runner.module_runner as mod

        assert not hasattr(mod, "_emit_progress"), (
            "module_runner defines its own _emit_progress — consolidate it"
        )

    def test_sequential_mode_uses_orchestrator(self, tmp_path):
        """Sequential run_modules must go through BatchOrchestrator,
        proving no duplicate sequential loop exists."""
        script = tmp_path / "tool.pyw"
        script.write_text("pass")
        manifest = _manifest_from_script(script)
        results = []
        mock_result = MagicMock()
        mock_result.returncode = 0
        with patch(
            "master_driver.batch_orchestrator.run_python_script",
            return_value=mock_result,
        ):
            run_modules(
                [
                    (
                        MagicMock(get=MagicMock(return_value=True)),
                        manifest,
                        [],
                    )
                ],
                False,
                str(tmp_path),
                lambda: None,
                results.append,
            )
        assert results == [1]


def test_arg_builder_reads_the_model_stage_list() -> None:
    """F-S1 follow-up: one tuple serves the args, both guards and select-all."""
    from audio_refinery.core import models
    from master_driver.runner.arg_builder import REFINERY_STAGES

    assert REFINERY_STAGES is models.REFINERY_STAGES


# Changed in 2.7.0: the dynamics settings reach the child (F-S2).
class TestDynamicsEmission:
    def test_dynamics_settings_reach_the_child_when_the_stage_is_on(self):
        from audio_suite_shared.dsp_dynamics import (
            CompressorSettings,
            LimiterSettings,
        )

        state = _make_state()
        config = _make_refinery_config()
        config.dynamics = True
        config.compressor_params = CompressorSettings(
            threshold_db=-24.0, ratio=6.0, makeup_db=1.5
        )
        config.limiter_params = LimiterSettings(ceiling_dbtp=-2.0, lookahead_ms=3.0)

        _, _, args = build_refinery_args(state, config)[0]

        stages = args[args.index("--stages") + 1].split(",")
        assert "dynamics" in stages
        assert args[args.index("--comp-threshold") + 1] == "-24.0"
        assert args[args.index("--comp-ratio") + 1] == "6.0"
        assert args[args.index("--comp-makeup") + 1] == "1.5"
        assert args[args.index("--limiter-ceiling") + 1] == "-2.0"
        assert args[args.index("--limiter-lookahead") + 1] == "3.0"

    def test_a_stage_off_config_sends_no_dynamics_flags(self):
        from audio_refinery.core.models import StageConfig

        state = _make_state()

        _, _, args = build_refinery_args(state, StageConfig())[0]

        assert "--comp-threshold" not in args
        assert "--limiter-ceiling" not in args
        assert "dynamics" not in args[args.index("--stages") + 1].split(",")

    def test_bpm_includes_the_subfolder_pair(self):
        state = _make_state()
        state.bpm_recursive = _bool_var(True)
        args_list = build_enrich_args(state)
        bpm_entry = next(e for e in args_list if "BPM" in e[1].name)
        assert "--recursive" in bpm_entry[2]
        assert "--no-recursive" not in bpm_entry[2]

    def test_key_includes_the_subfolder_pair(self):
        state = _make_state()
        state.key_recursive = _bool_var(True)
        args_list = build_enrich_args(state)
        key_entry = next(e for e in args_list if e[1].name == "Key Detector")
        assert "--recursive" in key_entry[2]
        assert "--no-recursive" not in key_entry[2]

    def test_tempo_includes_the_subfolder_pair(self):
        state = _make_state()
        state.tempo_recursive = _bool_var(True)
        args_list = build_enrich_args(state)
        tempo_entry = next(e for e in args_list if "Tempo" in e[1].name)
        assert "--recursive" in tempo_entry[2]
        assert "--no-recursive" not in tempo_entry[2]

    def test_the_analysis_pairs_are_negative_when_off(self):
        state = _make_state()
        for attr in ("bpm_recursive", "key_recursive", "tempo_recursive"):
            setattr(state, attr, _bool_var(False))
        args_list = build_enrich_args(state)
        for name in ("BPM Analyzer", "Key Detector", "Tempo Analyzer"):
            entry = next(e for e in args_list if e[1].name == name)
            assert "--no-recursive" in entry[2]
            assert "--recursive" not in entry[2]


class TestGenreSyncScope:
    """Genre Sync's pair follows its display flags, where its parser reads it."""

    def test_the_pair_follows_the_display_flags(self):
        state = _make_state()
        state.genre_sync_recursive = _bool_var(True)
        args_list = build_enrich_args(state)
        entry = next(e for e in args_list if e[1].name == "Genre Sync")
        assert entry[2][-1] == "--recursive"
        assert entry[2][-2] == "--no-parallel-run"

    def test_the_pair_is_negative_when_off(self):
        state = _make_state()
        state.genre_sync_recursive = _bool_var(False)
        args_list = build_enrich_args(state)
        entry = next(e for e in args_list if e[1].name == "Genre Sync")
        assert entry[2][-1] == "--no-recursive"


class TestStemSeparatorScope:
    """Stem Separator asks for the whole tree only when the card says so."""

    def test_the_scope_is_asked_for_when_on(self):
        state = _make_state()
        state.stem_separator_output_dir = _str_var("D:/stems")
        state.stem_recursive = _bool_var(True)
        entry = next(
            e for e in build_utility_args(state) if "Stem Separator" in e[1].name
        )
        assert "--recursive" in entry[2]

    def test_the_scope_is_negative_when_off(self):
        state = _make_state()
        state.stem_separator_output_dir = _str_var("D:/stems")
        state.stem_recursive = _bool_var(False)
        entry = next(
            e for e in build_utility_args(state) if "Stem Separator" in e[1].name
        )
        assert "--no-recursive" in entry[2]


class TestAlbumArtNormalizerRecursive:
    """The Album Art Normalizer batch step carries the scope pair (REC-2)."""

    @staticmethod
    def _args(state):
        return next(
            e for e in build_utility_args(state) if "Album Art Normalizer" in e[1].name
        )[2]

    def test_the_scope_is_positive_when_on(self):
        state = _make_state()
        state.art_normalizer_recursive = _bool_var(True)
        assert "--recursive" in self._args(state)

    def test_the_scope_is_negative_when_off(self):
        state = _make_state()
        state.art_normalizer_recursive = _bool_var(False)
        assert "--no-recursive" in self._args(state)


class TestAlbumArtNormalizerMode:
    """The Album Art Normalizer batch step follows the UTIL Mode control strip."""

    @staticmethod
    def _args(state):
        return next(
            e for e in build_utility_args(state) if "Album Art Normalizer" in e[1].name
        )[2]

    def test_live_update_emits_the_live_flag(self):
        args = self._args(_make_state(util_global_mode="Live Update"))
        assert "--live" in args
        assert "--dry" not in args

    def test_dry_run_emits_the_dry_flag(self):
        args = self._args(_make_state(util_global_mode="Dry Run"))
        assert "--dry" in args
        assert "--live" not in args


class TestLyricsManagerRecursive:
    """The Lyrics Manager batch step carries the scope pair (REC-2)."""

    @staticmethod
    def _args(state):
        return next(e for e in build_enrich_args(state) if "Lyrics" in e[1].name)[2]

    def test_the_scope_is_positive_when_on(self):
        state = _make_state()
        state.lyrics_recursive = _bool_var(True)
        assert "--recursive" in self._args(state)

    def test_the_scope_is_negative_when_off(self):
        state = _make_state()
        state.lyrics_recursive = _bool_var(False)
        assert "--no-recursive" in self._args(state)


class TestRestorationRecursive:
    """The Restoration batch step carries the scope pair (REC-2)."""

    @staticmethod
    def _args(state):
        return next(e for e in build_utility_args(state) if "Restoration" in e[1].name)[
            2
        ]

    def test_the_scope_is_positive_when_on(self):
        state = _make_state()
        state.restoration_recursive = _bool_var(True)
        assert "--recursive" in self._args(state)

    def test_the_scope_is_negative_when_off(self):
        state = _make_state()
        state.restoration_recursive = _bool_var(False)
        assert "--no-recursive" in self._args(state)


class TestChannelToolsRecursive:
    """The Channel Tools batch step carries the scope pair (REC-2)."""

    @staticmethod
    def _args(state):
        return next(
            e for e in build_utility_args(state) if "Channel Tools" in e[1].name
        )[2]

    def test_the_scope_is_positive_when_on(self):
        state = _make_state()
        state.channel_tools_recursive = _bool_var(True)
        assert "--recursive" in self._args(state)

    def test_the_scope_is_negative_when_off(self):
        state = _make_state()
        state.channel_tools_recursive = _bool_var(False)
        assert "--no-recursive" in self._args(state)


class TestRefineryRecursive:
    """The Refine step tells the child which scan scope it is about (REC-3)."""

    @staticmethod
    def _args(state: Any) -> list[str]:
        return build_refinery_args(state, _make_refinery_config())[0][2]

    def test_off_emits_the_negative_spelling(self):
        state = _make_state()
        state.refinery_recursive = _bool_var(False)

        assert "--no-recursive" in self._args(state)
        assert "--recursive" not in self._args(state)

    def test_on_emits_the_positive_spelling(self):
        state = _make_state()
        state.refinery_recursive = _bool_var(True)

        assert "--recursive" in self._args(state)
        assert "--no-recursive" not in self._args(state)


class TestEnrichRecursiveScope:
    """The ENRICH cards' scan scope reaches the child's argv (REC-2)."""

    @staticmethod
    def _args(state, tool_id: str) -> list[str]:
        return next(
            args
            for _toggle, manifest, args in build_enrich_args(state)
            if manifest.id == tool_id
        )

    def test_fingerprinter_is_off_by_default(self):
        state = _make_state()
        state.fingerprinter_recursive = _bool_var(False)

        args = self._args(state, "fingerprinter")
        assert "--no-recursive" in args
        assert "--recursive" not in args

    def test_fingerprinter_on_is_passed(self):
        state = _make_state()
        state.fingerprinter_recursive = _bool_var(True)

        args = self._args(state, "fingerprinter")
        assert "--recursive" in args
        assert "--no-recursive" not in args

    def test_replaygain_is_off_by_default(self):
        state = _make_state()
        state.rg_recursive = _bool_var(False)

        args = self._args(state, "replaygain")
        assert "--no-recursive" in args
        assert "--recursive" not in args

    def test_replaygain_on_is_passed(self):
        state = _make_state()
        state.rg_recursive = _bool_var(True)

        args = self._args(state, "replaygain")
        assert "--recursive" in args
        assert "--no-recursive" not in args

    def test_replaygain_tag_mode_is_passed(self):
        state = _make_state()
        state.rg_tag_mode = _str_var("r128")

        args = self._args(state, "replaygain")
        assert args[args.index("--tag-mode") + 1] == "r128"

    def test_replaygain_tag_mode_defaults_to_auto(self):
        state = _make_state()
        state.rg_tag_mode = _str_var("auto")

        args = self._args(state, "replaygain")
        assert args[args.index("--tag-mode") + 1] == "auto"

    def test_replaygain_apply_gain_is_off_by_default(self):
        state = _make_state()
        state.rg_apply_gain = _bool_var(False)

        args = self._args(state, "replaygain")
        assert "--no-apply-gain" in args
        assert "--apply-gain" not in args

    def test_replaygain_apply_gain_is_passed(self):
        state = _make_state()
        state.rg_apply_gain = _bool_var(True)

        args = self._args(state, "replaygain")
        assert "--apply-gain" in args
        assert "--no-apply-gain" not in args
