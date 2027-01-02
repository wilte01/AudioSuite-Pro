"""
Changed in 4.1.0: W4-14 shares ASX Playlist Extractor's scope and locks its
card-change, card-settings, external declaration and legacy-migration paths.
Changed in 4.1.0: W4-12 shares the Pitch / Time mode and two slider values and
locks their card-change, card-settings, external declaration and legacy-migration
paths.
Changed in 4.1.0: W4-11 shares the CUE Sheet Generator's sheet file and two
album fields and locks their card-change, card-settings, external declaration
and legacy-migration paths.
Changed in 4.1.0: W4-8 shares the four Duplicate Finder settings and locks
their card-change, card-settings, external declaration and legacy-migration
paths.
Changed in 4.1.0: W4-7 shares the seven Spectral Viewer settings and locks
their card-change, card-settings, external declaration and legacy-migration
paths.
Changed in 4.1.0: W4-6 shares the four Waveform Editor batch settings and
locks their card-change, card-settings, external declaration and
legacy-migration paths.
Changed in 4.1.0: W4-5 shares all fifteen Stem Separator settings and locks
their window/card round trip, external declaration and legacy aliases.
Changed in 4.1.0: W4-3 shares Tag Field Updater's five settings and locks
their window/card round trip, external declaration and legacy aliases.
Changed in 4.1.0: W4-2 shares all seven Spectral Repair settings and locks
their window/card round trip, external declaration and legacy aliases.
Changed in 4.1.0: W2-4, W2-3, W2-2 and W2-1 shared saved preferences.
Changed in 4.1.0: W3-1 shares the four Metadata Scrubber switch saved values
and locks the card-change, card-settings and legacy-migration paths.
Changed in 4.1.0: W3-2 shares the four ReplayGain Analyzer settings and
locks the card-change, card-settings and legacy-migration paths.
Changed in 4.1.0: W3-3 shares Album Genre Tagger's scope and coverage and
locks the card-change, card-settings and legacy-migration paths.
Changed in 4.1.0: W3-10 shares Genre Sync's scope and locks its window/card
round trip, external declaration and legacy aliases.
Changed in 4.1.0: W3-9 shares Tempo Analyzer's naming scheme and scope and
locks their window/card round trip, external declaration and legacy aliases.
Changed in 4.1.0: W3-8 shares Lyrics Manager's seven settings and locks their
window/card round trip, external declaration and legacy aliases.
Changed in 4.1.0: W3-7 shares Mood Analyzer's four settings and locks their
window/card round trip, external declaration and legacy aliases.
Changed in 4.1.0: W3-6 shares Key Detector's four settings and locks their
window/card round trip, external declaration and legacy aliases.
Changed in 4.1.0: W3-5 shares BPM Analyzer's six settings and locks their
card-change, card-settings and legacy-migration paths.
Changed in 3.8.0: WP-9 CD Ripper archival tests/contracts.
Tests for master_driver.state.app_state (AppState) and
         audio_suite_shared.suite_config (replaces former master_driver.state.config)

Changed in 3.2.0: the Refinery's scope variable reads the shared constant
(REC-3).
Changed in 3.2.0: the ENRICH tab's global scope variable (Q-2 follow-up).
Changed in 3.4.0: the CD Ripper's quality variable.
Changed in 3.4.0: the Library Statistics scan mode names the window's own three
modes, its Camelot tick replaces the duplicated refresh flag, and the File
Reorganizer's pattern editors start at the templates the window pre-fills.


Strategy — real tkinter, shared session root (see conftest.py)
-------------------------------------------------------------------------------
conftest.py creates one hidden Tk() root for the whole pytest session before
any test module is collected, so real tk.BooleanVar / StringVar / IntVar
work normally here without each test needing to pass a root around
explicitly. AppState's variables are genuine tkinter Var objects; their
.get() and .set() behave exactly as in production.

Changed in 2.0.0: the expected toggle set gains ``stem_separator``
(Sprint 6, Item 6.1).
Changed in 2.6.0: the expected toggle set gains ``cue_sheet`` (F-E8).

Changed in 2.3.0: the expected toggle set gains ``duplicate_finder`` and
``restoration`` (PLAN_functional_backlog.md F-02, F-08a).

Changed in 2.3.1 (U-03, released in 2.6.0): the five retired DSP tools leave
the expected toggle set with their card options, because the toggles are
generated from ``driver_manifests``.

What is tested
--------------
AppState
  • All attributes exist after __init__
  • Default values for every field
  • module_toggles dict has the expected keys
  • font_sizes_vars dict has the expected keys and IntVar defaults
  • converter_all_formats composition
  • converter_available_formats initial state

suite_config (load_app_state / save_app_state / save_palette)
  • load_app_state() sets dir_path, palette_var, font_family_var from a JSON file
  • load_app_state() with a missing file leaves state at defaults (empty/Purple/Arial)
  • load_app_state() with corrupt JSON leaves state at defaults
  • save_app_state() writes last_directory, palette, font_family, font_sizes to JSON
  • save_app_state() round-trips with load_app_state()
  • save_palette() persists palette, preserving other keys
  • save_palette() on a missing file creates the file
  • font_sizes round-trip

Changed in 1.0.1: updates the expected key set after the completeness/detail keys were
removed.

Changed in 1.2.0: covers the new fingerprinter MusicBrainz / ISRC keys.

Changed in 1.3.0: the expected toggle-key set adds ``spectral_viewer``.
Changed in 1.4.0: the worker default is read from default_max_workers().

Changed in 2.1.0: plugin tools contribute their own toggle keys.
Changed in 2.5.0: the frozen toggle set gains the Channel Tools utility (F-E6).
Changed in 2.7.0: the pitch/time toggle and its controls (F-S4).

Changed in 2.8.0: the state lock no longer expects the denoiser's amount.
Changed in 3.6.0: the Waveform Editor toggle and option variables (WP-1).
Changed in 4.1.0: W4-1 locks Restoration's nine shared preferences.
"""

import json

import pytest

from audio_suite_shared import suite_config
from file_reorganizer.core.defaults import DEFAULT_SPECIFIC, DEFAULT_VARIOUS
from master_driver.state.app_state import AppState

# ===========================================================================
# Fixtures
# ===========================================================================


@pytest.fixture()
def state(root):
    """A fresh AppState. Depends on the shared session `root` (conftest.py)
    so tkinter has a default root to attach its Var objects to; AppState
    itself doesn't take root as a parameter, it relies on tkinter's
    implicit default-root mechanism."""
    return AppState()


@pytest.fixture()
def cfg_path(tmp_path, monkeypatch):
    """Redirect suite_config to write its JSON file inside tmp_path."""
    suite_config._invalidate_cache()
    cfg_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", cfg_file)
    monkeypatch.setattr(suite_config, "_LOCK_PATH", cfg_file.with_suffix(".json.lock"))
    return cfg_file


# ===========================================================================
# AppState — attribute existence
# ===========================================================================


class TestAppStateAttributeExistence:
    # ── Core controls ──────────────────────────────────────────────────────

    def test_dir_path_exists(self, state):
        assert hasattr(state, "dir_path")

    def test_global_mode_exists(self, state):
        assert hasattr(state, "global_mode")

    def test_auto_start_exists(self, state):
        assert hasattr(state, "auto_start")

    def test_auto_end_exists(self, state):
        assert hasattr(state, "auto_end")

    def test_select_all_var_exists(self, state):
        assert hasattr(state, "select_all_var")

    def test_clear_logs_var_exists(self, state):
        assert hasattr(state, "clear_logs_var")

    # ── Settings ───────────────────────────────────────────────────────────

    def test_palette_var_exists(self, state):
        assert hasattr(state, "palette_var")

    def test_theme_mode_var_exists(self, state):
        assert hasattr(state, "theme_mode_var")

    def test_font_family_var_exists(self, state):
        assert hasattr(state, "font_family_var")

    def test_font_sizes_vars_exists(self, state):
        assert hasattr(state, "font_sizes_vars")

    # ── Module toggles ─────────────────────────────────────────────────────

    def test_module_toggles_exists(self, state):
        assert hasattr(state, "module_toggles")

    # ── Per-module options ─────────────────────────────────────────────────

    def test_scrubber_preserve_lyrics_exists(self, state):
        assert hasattr(state, "scrubber_preserve_lyrics")

    def test_album_genre_coverage_exists(self, state):
        assert hasattr(state, "album_genre_coverage")

    def test_album_genre_recursive_exists(self, state):
        assert hasattr(state, "album_genre_recursive")

    def test_rg_lufs_exists(self, state):
        assert hasattr(state, "rg_lufs")

    def test_rg_tag_mode_exists(self, state):
        assert hasattr(state, "rg_tag_mode")

    def test_rg_apply_gain_exists(self, state):
        assert hasattr(state, "rg_apply_gain")

    def test_bpm_range_min_exists(self, state):
        assert hasattr(state, "bpm_range_min")

    def test_bpm_range_max_exists(self, state):
        assert hasattr(state, "bpm_range_max")

    def test_bpm_duration_exists(self, state):
        assert hasattr(state, "bpm_duration")

    def test_lyrics_provider_exists(self, state):
        assert hasattr(state, "lyrics_provider")

    def test_lyrics_request_timeout_exists(self, state):
        assert hasattr(state, "lyrics_request_timeout")

    def test_lyrics_skip_existing_exists(self, state):
        assert hasattr(state, "lyrics_skip_existing")

    def test_lyrics_plain_fallback_exists(self, state):
        assert hasattr(state, "lyrics_plain_fallback")

    def test_lyrics_parallel_exists(self, state):
        assert hasattr(state, "lyrics_parallel")

    def test_lyrics_workers_exists(self, state):
        assert hasattr(state, "lyrics_workers")

    def test_tempo_scheme_exists(self, state):
        assert hasattr(state, "tempo_scheme")

    def test_key_duration_exists(self, state):
        assert hasattr(state, "key_duration")

    def test_art_res_exists(self, state):
        assert hasattr(state, "art_res")

    def test_art_purge_exists(self, state):
        assert hasattr(state, "art_purge")

    # ── Utilities ──────────────────────────────────────────────────────────

    def test_converter_toggle_exists(self, state):
        assert hasattr(state, "converter_toggle")

    def test_converter_output_format_exists(self, state):
        assert hasattr(state, "converter_output_format")

    def test_converter_quality_exists(self, state):
        assert hasattr(state, "converter_quality")

    def test_converter_delete_originals_exists(self, state):
        assert hasattr(state, "converter_delete_originals")

    def test_converter_output_dir_exists(self, state):
        assert hasattr(state, "converter_output_dir")

    def test_asx_extractor_toggle_exists(self, state):
        assert hasattr(state, "asx_extractor_toggle")

    def test_cd_ripper_toggle_exists(self, state):
        assert hasattr(state, "cd_ripper_toggle")

    def test_util_global_mode_exists(self, state):
        assert hasattr(state, "util_global_mode")

    def test_util_auto_start_exists(self, state):
        assert hasattr(state, "util_auto_start")

    def test_util_auto_end_exists(self, state):
        assert hasattr(state, "util_auto_end")

    def test_util_select_all_var_exists(self, state):
        assert hasattr(state, "util_select_all_var")

    def test_util_clear_logs_var_exists(self, state):
        assert hasattr(state, "util_clear_logs_var")

    # ── Format lists ───────────────────────────────────────────────────────

    def test_converter_lossy_formats_exists(self, state):
        assert hasattr(state, "converter_lossy_formats")

    def test_converter_lossless_formats_exists(self, state):
        assert hasattr(state, "converter_lossless_formats")

    def test_converter_all_formats_exists(self, state):
        assert hasattr(state, "converter_all_formats")

    def test_converter_available_formats_exists(self, state):
        assert hasattr(state, "converter_available_formats")

    # ── Refinery ───────────────────────────────────────────────────────────

    def test_refinery_source_exists(self, state):
        assert hasattr(state, "refinery_source")

    def test_refinery_output_exists(self, state):
        assert hasattr(state, "refinery_output")

    def test_refinery_auto_start_exists(self, state):
        assert hasattr(state, "refinery_auto_start")

    def test_refinery_auto_end_exists(self, state):
        assert hasattr(state, "refinery_auto_end")

    def test_refinery_select_all_var_exists(self, state):
        assert hasattr(state, "refinery_select_all_var")

    # ── Fingerprinter ──────────────────────────────────────────────────────

    def test_fingerprinter_lookup_exists(self, state):
        assert hasattr(state, "fingerprinter_lookup")

    def test_fingerprinter_write_tags_exists(self, state):
        assert hasattr(state, "fingerprinter_write_tags")

    def test_fingerprinter_write_mbids_exists(self, state):
        assert hasattr(state, "fingerprinter_write_mbids")

    def test_fingerprinter_mbid_region_exists(self, state):
        assert hasattr(state, "fingerprinter_mbid_region")

    def test_fingerprinter_musicbrainz_exists(self, state):
        assert hasattr(state, "fingerprinter_musicbrainz")

    def test_fingerprinter_write_isrc_exists(self, state):
        assert hasattr(state, "fingerprinter_write_isrc")

    def test_fingerprinter_threshold_exists(self, state):
        assert hasattr(state, "fingerprinter_threshold")

    def test_fingerprinter_max_length_exists(self, state):
        assert hasattr(state, "fingerprinter_max_length")

    def test_fingerprinter_fpcalc_exists(self, state):
        assert hasattr(state, "fingerprinter_fpcalc")

    def test_fingerprinter_api_key_exists(self, state):
        assert hasattr(state, "fingerprinter_api_key")

    # ── Converter extras ───────────────────────────────────────────────────

    def test_converter_sample_rate_exists(self, state):
        assert hasattr(state, "converter_sample_rate")

    def test_converter_bit_depth_exists(self, state):
        assert hasattr(state, "converter_bit_depth")

    def test_converter_normalize_mp3_exists(self, state):
        assert hasattr(state, "converter_normalize_mp3")

    def test_converter_target_lufs_exists(self, state):
        assert hasattr(state, "converter_target_lufs")

    # Changed in 3.6.0: the WP-4 encoding option variables.
    def test_converter_encoding_options_exist(self, state):
        for name in (
            "converter_bitrate_kbps",
            "converter_rate_mode",
            "converter_resampler",
            "converter_copy_stream",
            "converter_overwrite",
        ):
            assert hasattr(state, name), name

    # ── Album Art Normalizer ───────────────────────────────────────────────

    def test_art_normalizer_size_exists(self, state):
        assert hasattr(state, "art_normalizer_size")

    # ── Library Stats ──────────────────────────────────────────────────────

    def test_library_stats_incremental_exists(self, state):
        assert hasattr(state, "library_stats_incremental")

    def test_library_stats_camelot_exists(self, state):
        assert hasattr(state, "library_stats_camelot")

    def test_library_stats_export_csv_exists(self, state):
        assert hasattr(state, "library_stats_export_csv")

    def test_library_stats_export_rekordbox_exists(self, state):
        # Changed in 3.8.0: the Rekordbox XML collection export (WP-10).
        assert hasattr(state, "library_stats_export_rekordbox")

    def test_library_stats_export_json_exists(self, state):
        assert hasattr(state, "library_stats_export_json")

    # ── File Reorganizer ───────────────────────────────────────────────────

    def test_file_reorg_output_dir_exists(self, state):
        assert hasattr(state, "file_reorg_output_dir")

    def test_file_reorg_action_exists(self, state):
        assert hasattr(state, "file_reorg_action")

    def test_file_reorg_specific_pattern_exists(self, state):
        assert hasattr(state, "file_reorg_specific_pattern")

    def test_file_reorg_various_pattern_exists(self, state):
        assert hasattr(state, "file_reorg_various_pattern")

    # ── CD Ripper ──────────────────────────────────────────────────────────

    def test_cd_ripper_output_dir_exists(self, state):
        assert hasattr(state, "cd_ripper_output_dir")

    def test_cd_ripper_format_exists(self, state):
        assert hasattr(state, "cd_ripper_format")

    def test_cd_ripper_tracks_exists(self, state):
        assert hasattr(state, "cd_ripper_tracks")

    def test_cd_ripper_quality_exists(self, state):
        assert hasattr(state, "cd_ripper_quality")

    def test_cd_ripper_verify_exists(self, state):
        assert hasattr(state, "cd_ripper_verify")

    def test_cd_ripper_cue_exists(self, state):
        assert hasattr(state, "cd_ripper_cue")

    def test_cd_ripper_wp9_read_controls_exist(self, state):
        assert hasattr(state, "cd_ripper_read_mode")
        assert hasattr(state, "cd_ripper_read_attempts")
        assert hasattr(state, "cd_ripper_test_and_copy")


# ===========================================================================
# AppState — default values
# ===========================================================================


class TestAppStateDefaults:
    def test_global_mode_default(self, state):
        assert state.global_mode.get() == "Dry Run"

    def test_auto_start_default_false(self, state):
        assert state.auto_start.get() is False

    def test_auto_end_default_false(self, state):
        assert state.auto_end.get() is False

    def test_select_all_var_default_false(self, state):
        assert state.select_all_var.get() is False

    def test_clear_logs_var_default_false(self, state):
        assert state.clear_logs_var.get() is False

    def test_palette_var_default(self, state):
        assert state.palette_var.get() == "Purple"

    def test_theme_mode_var_default(self, state):
        assert state.theme_mode_var.get() == "Light"

    def test_font_family_var_default(self, state):
        assert state.font_family_var.get() == "Arial"

    def test_scrubber_preserve_lyrics_default_true(self, state):
        assert state.scrubber_preserve_lyrics.get() is True

    def test_album_genre_coverage_default(self, state):
        assert state.album_genre_coverage.get() == "50"

    def test_album_genre_recursive_default(self, state):
        from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

        assert state.album_genre_recursive.get() is DEFAULT_RECURSIVE_SCAN

    def test_rg_lufs_default(self, state):
        assert state.rg_lufs.get() == "-16.0"

    def test_rg_tag_mode_default(self, state):
        assert state.rg_tag_mode.get() == "auto"

    def test_rg_apply_gain_default(self, state):
        assert state.rg_apply_gain.get() is False

    def test_bpm_range_min_default(self, state):
        assert state.bpm_range_min.get() == "75"

    def test_bpm_range_max_default(self, state):
        assert state.bpm_range_max.get() == "175"

    def test_bpm_duration_default(self, state):
        from audio_suite_shared.constants import DEFAULT_BPM_ANALYSIS_SECONDS

        # The driver starts at the same window as the GUI and the CLI (D139).
        assert state.bpm_duration.get() == str(DEFAULT_BPM_ANALYSIS_SECONDS)

    def test_lyrics_provider_default(self, state):
        assert state.lyrics_provider.get() == "lrclib"

    def test_lyrics_request_timeout_default(self, state):
        assert state.lyrics_request_timeout.get() == "10"

    def test_lyrics_skip_existing_default_true(self, state):
        assert state.lyrics_skip_existing.get() is True

    def test_lyrics_plain_fallback_default_true(self, state):
        assert state.lyrics_plain_fallback.get() is True

    def test_lyrics_parallel_default_false(self, state):
        assert state.lyrics_parallel.get() is False

    def test_lyrics_workers_default(self, state):
        from audio_suite_shared.constants import default_max_workers

        assert state.lyrics_workers.get() == str(default_max_workers())

    def test_tempo_scheme_default(self, state):
        assert state.tempo_scheme.get() == "Italian"

    def test_key_duration_default(self, state):
        from audio_suite_shared.constants import DEFAULT_ANALYSIS_SECONDS

        assert state.key_duration.get() == str(DEFAULT_ANALYSIS_SECONDS)

    def test_art_res_default(self, state):
        assert state.art_res.get() == "800"

    def test_art_purge_default_true(self, state):
        assert state.art_purge.get() is True

    def test_converter_output_format_default(self, state):
        assert state.converter_output_format.get() == "mp3"

    def test_converter_quality_default(self, state):
        assert state.converter_quality.get() == "highest"

    def test_converter_delete_originals_default_false(self, state):
        assert state.converter_delete_originals.get() is False

    def test_converter_output_dir_default_empty(self, state):
        assert state.converter_output_dir.get() == ""

    def test_converter_toggle_default_false(self, state):
        assert state.converter_toggle.get() is False

    def test_asx_extractor_toggle_default_false(self, state):
        assert state.asx_extractor_toggle.get() is False

    def test_cd_ripper_toggle_default_false(self, state):
        assert state.cd_ripper_toggle.get() is False

    def test_util_global_mode_default(self, state):
        assert state.util_global_mode.get() == "Dry Run"

    def test_util_auto_start_default_false(self, state):
        assert state.util_auto_start.get() is False

    def test_util_auto_end_default_false(self, state):
        assert state.util_auto_end.get() is False

    def test_util_select_all_var_default_false(self, state):
        assert state.util_select_all_var.get() is False

    def test_util_clear_logs_var_default_false(self, state):
        assert state.util_clear_logs_var.get() is False

    def test_refinery_source_default_empty(self, state):
        assert state.refinery_source.get() == ""

    def test_refinery_output_default_empty(self, state):
        assert state.refinery_output.get() == ""

    def test_refinery_auto_start_default_false(self, state):
        assert state.refinery_auto_start.get() is False

    def test_refinery_auto_end_default_false(self, state):
        assert state.refinery_auto_end.get() is False

    def test_refinery_select_all_var_default_false(self, state):
        assert state.refinery_select_all_var.get() is False

    def test_dir_path_default_empty(self, state):
        assert state.dir_path.get() == ""

    def test_fingerprinter_lookup_default_true(self, state):
        assert state.fingerprinter_lookup.get() is True

    def test_fingerprinter_write_tags_default_false(self, state):
        assert state.fingerprinter_write_tags.get() is False

    def test_fingerprinter_write_mbids_default_false(self, state):
        assert state.fingerprinter_write_mbids.get() is False

    def test_fingerprinter_mbid_region_default_empty(self, state):
        assert state.fingerprinter_mbid_region.get() == ""

    def test_fingerprinter_musicbrainz_default_false(self, state):
        assert state.fingerprinter_musicbrainz.get() is False

    def test_fingerprinter_write_isrc_default_false(self, state):
        assert state.fingerprinter_write_isrc.get() is False

    def test_fingerprinter_threshold_default(self, state):
        assert state.fingerprinter_threshold.get() == "0.5"

    def test_fingerprinter_max_length_default(self, state):
        assert state.fingerprinter_max_length.get() == "120"

    def test_fingerprinter_fpcalc_default_empty(self, state):
        assert state.fingerprinter_fpcalc.get() == ""

    def test_fingerprinter_api_key_default_empty(self, state):
        assert state.fingerprinter_api_key.get() == ""

    def test_fingerprinter_submit_isrc_exists(self, state):
        assert hasattr(state, "fingerprinter_submit_isrc")
        assert state.fingerprinter_submit_isrc.get() is False

    def test_fingerprinter_album_mode_exists(self, state):
        assert hasattr(state, "fingerprinter_album_mode")
        assert state.fingerprinter_album_mode.get() is False

    def test_fingerprinter_mb_token_exists(self, state):
        assert hasattr(state, "fingerprinter_mb_token")
        assert state.fingerprinter_mb_token.get() == ""

    def test_fingerprinter_status_vars_exist(self, state):
        assert hasattr(state, "fingerprinter_api_key_status")
        assert hasattr(state, "fingerprinter_mb_token_status")

    def test_converter_sample_rate_default(self, state):
        assert state.converter_sample_rate.get() == "source"

    def test_converter_bit_depth_default(self, state):
        assert state.converter_bit_depth.get() == "auto"

    def test_converter_normalize_mp3_default_false(self, state):
        assert state.converter_normalize_mp3.get() is False

    def test_converter_dither_default_true(self, state):
        assert state.converter_dither.get() is True

    def test_converter_target_lufs_default(self, state):
        assert state.converter_target_lufs.get() == "-16.0"

    def test_converter_encoding_option_defaults(self, state):
        assert state.converter_bitrate_kbps.get() == ""
        assert state.converter_rate_mode.get() == "auto"
        assert state.converter_resampler.get() == "soxr"
        assert state.converter_copy_stream.get() is False
        assert state.converter_overwrite.get() == "replace"

    def test_art_normalizer_size_default(self, state):
        assert state.art_normalizer_size.get() == "800"

    def test_library_stats_incremental_default_incremental(self, state):
        assert state.library_stats_incremental.get() == "Incremental Scan"

    def test_library_stats_camelot_default_false(self, state):
        assert state.library_stats_camelot.get() is False

    def test_library_stats_export_csv_default_empty(self, state):
        assert state.library_stats_export_csv.get() == ""

    def test_library_stats_export_json_default_empty(self, state):
        assert state.library_stats_export_json.get() == ""

    def test_library_stats_export_rekordbox_default_empty(self, state):
        assert state.library_stats_export_rekordbox.get() == ""

    def test_file_reorg_output_dir_default_empty(self, state):
        assert state.file_reorg_output_dir.get() == ""

    def test_file_reorg_action_default_copy(self, state):
        assert state.file_reorg_action.get() == "copy"

    def test_file_reorg_specific_pattern_default_template(self, state):
        assert state.file_reorg_specific_pattern.get() == DEFAULT_SPECIFIC

    def test_file_reorg_various_pattern_default_template(self, state):
        assert state.file_reorg_various_pattern.get() == DEFAULT_VARIOUS

    def test_cd_ripper_output_dir_default_empty(self, state):
        assert state.cd_ripper_output_dir.get() == ""

    def test_cd_ripper_format_default(self, state):
        assert state.cd_ripper_format.get() == "flac"

    def test_cd_ripper_tracks_default_empty(self, state):
        assert state.cd_ripper_tracks.get() == ""

    def test_cd_ripper_cue_default_false(self, state):
        assert state.cd_ripper_cue.get() is False

    def test_cd_ripper_wp9_defaults(self, state):
        assert state.cd_ripper_read_mode.get() == "secure"
        assert state.cd_ripper_read_attempts.get() == "4"
        assert state.cd_ripper_test_and_copy.get() is False


# ===========================================================================
# AppState — module_toggles
# ===========================================================================


class TestModuleToggles:
    EXPECTED_KEYS = {
        # Enrich tools
        "scrubber",
        "album_genre",
        "genre_sync",
        "replaygain",
        "bpm",
        "tempo",
        "key",
        "fingerprinter",
        "mood_analyzer",
        "art",
        # Utility tools
        "converter",
        "asx_extractor",
        "cue_sheet",
        "album_art_normalizer",
        # F-E10 follow-up: the artwork extraction job's batch step.
        "artwork",
        "cd_ripper",
        "library_stats",
        "file_reorganizer",
        "tag_field_updater",
        "tag_editor",
        "lyrics_manager",
        "undo_tag_edits",
        "spectral_viewer",
        # Changed in 3.0.0: the spectral repair editor (F-M2 order #5).
        "spectral_repair",
        "stem_separator",
        # F-02 / F-08a: the registry generates a toggle for every manifest with
        # a launcher, so a new tool appears here without an AppState edit.
        "duplicate_finder",
        "restoration",
        # F-E6: the channel utility's card, registered from its manifest.
        "channel_tools",
        # Plugin tools (from the shipped example plugin; the registry
        # generates a toggle for every manifest with a launcher)
        "example_tool",
        # Refinery
        "audio_refinery",
        "track_splitter",
        "audio_joiner",
        # F-S4: the pitch/time tool's card, registered from its manifest.
        "pitch_time",
        # Changed in 3.6.0: the Waveform Editor card, registered from its
        # manifest (WP-1).
        "waveform_editor",
    }

    def test_all_expected_keys_present(self, state):
        assert self.EXPECTED_KEYS == set(state.module_toggles.keys())

    def test_all_toggles_default_false(self, state):
        for key, var in state.module_toggles.items():
            assert var.get() is False, f"{key} should default to False"

    def test_toggle_can_be_set(self, state):
        state.module_toggles["bpm"].set(True)
        assert state.module_toggles["bpm"].get() is True

    def test_toggles_are_independent(self, state):
        state.module_toggles["bpm"].set(True)
        assert state.module_toggles["tempo"].get() is False


# ===========================================================================
# AppState — font_sizes_vars
# ===========================================================================


class TestFontSizesVars:
    EXPECTED_SIZES = {
        "Header": 16,
        "Title_L": 22,
        "Title": 14,
        "Button": 11,
        "Label": 10,
        "Body": 9,
        "Caption": 8,
        "Micro": 7,
        "Mono": 9,
    }

    def test_all_size_keys_present(self, state):
        assert set(self.EXPECTED_SIZES.keys()) == set(state.font_sizes_vars.keys())

    @pytest.mark.parametrize(
        "key,expected",
        [
            ("Header", 16),
            ("Title_L", 22),
            ("Title", 14),
            ("Button", 11),
            ("Label", 10),
            ("Body", 9),
            ("Caption", 8),
            ("Micro", 7),
            ("Mono", 9),
        ],
    )
    def test_default_value(self, state, key, expected):
        assert state.font_sizes_vars[key].get() == expected

    def test_size_can_be_updated(self, state):
        state.font_sizes_vars["Header"].set(20)
        assert state.font_sizes_vars["Header"].get() == 20


# ===========================================================================
# AppState — format lists
# ===========================================================================


class TestConverterFormatLists:
    def test_lossy_formats_non_empty(self, state):
        assert len(state.converter_lossy_formats) > 0

    def test_lossless_formats_non_empty(self, state):
        assert len(state.converter_lossless_formats) > 0

    def test_all_formats_lists_supported_outputs(self, state):
        from music_format_converter.core.formats import ALL_OUTPUT_FORMATS

        assert state.converter_all_formats == list(ALL_OUTPUT_FORMATS)

    def test_available_formats_matches_all(self, state):
        assert state.converter_available_formats == list(state.converter_all_formats)

    def test_mp3_in_lossy(self, state):
        assert "mp3" in state.converter_lossy_formats

    def test_mp4_in_lossy(self, state):
        assert "mp4" in state.converter_lossy_formats

    def test_flac_in_lossless(self, state):
        assert "flac" in state.converter_lossless_formats

    def test_aiff_aif_in_lossless(self, state):
        assert "aiff" in state.converter_lossless_formats
        assert "aif" in state.converter_lossless_formats

    def test_no_overlap_between_lossy_and_lossless(self, state):
        overlap = set(state.converter_lossy_formats) & set(
            state.converter_lossless_formats
        )
        assert overlap == set()


# ===========================================================================
# suite_config.load_app_state
# ===========================================================================


class TestSuiteConfigLoad:
    def test_load_sets_dir_path(self, state, cfg_path):
        cfg_path.write_text(json.dumps({"last_directory": "/music/jazz"}))
        suite_config.load_app_state(state)
        assert state.dir_path.get() == "/music/jazz"

    def test_load_sets_palette(self, state, cfg_path):
        cfg_path.write_text(json.dumps({"palette": "Blue"}))
        suite_config.load_app_state(state)
        assert state.palette_var.get() == "Blue"

    def test_load_sets_font_family(self, state, cfg_path):
        cfg_path.write_text(json.dumps({"font_family": "Helvetica"}))
        suite_config.load_app_state(state)
        assert state.font_family_var.get() == "Helvetica"

    def test_load_sets_font_sizes(self, state, cfg_path):
        cfg_path.write_text(json.dumps({"font_sizes": {"Header": 20, "Body": 12}}))
        suite_config.load_app_state(state)
        assert state.font_sizes_vars["Header"].get() == 20
        assert state.font_sizes_vars["Body"].get() == 12

    def test_load_missing_file_uses_defaults(self, state, cfg_path):
        suite_config.load_app_state(state)
        assert state.dir_path.get() == ""
        assert state.palette_var.get() == "Purple"
        assert state.font_family_var.get() == "Arial"

    def test_load_corrupt_json_uses_defaults(self, state, cfg_path):
        cfg_path.write_text("{ this is not json }")
        suite_config.load_app_state(state)
        assert state.dir_path.get() == ""
        assert state.palette_var.get() == "Purple"

    def test_load_partial_json_only_updates_present_keys(self, state, cfg_path):
        cfg_path.write_text(json.dumps({"last_directory": "/rock"}))
        suite_config.load_app_state(state)
        assert state.palette_var.get() == "Purple"
        assert state.dir_path.get() == "/rock"

    def test_load_ignores_unknown_keys(self, state, cfg_path):
        cfg_path.write_text(
            json.dumps({"last_directory": "/x", "unknown_key": "value"})
        )
        suite_config.load_app_state(state)
        assert state.dir_path.get() == "/x"

    def test_load_font_size_only_updates_present_keys(self, state, cfg_path):
        cfg_path.write_text(json.dumps({"font_sizes": {"Header": 24}}))
        suite_config.load_app_state(state)
        assert state.font_sizes_vars["Header"].get() == 24
        assert state.font_sizes_vars["Body"].get() == 9


# ===========================================================================
# suite_config.save_app_state
# ===========================================================================


class TestSuiteConfigSave:
    def test_save_writes_last_directory(self, state, cfg_path):
        state.dir_path.set("/my/music")
        suite_config.save_app_state(state)
        data = json.loads(cfg_path.read_text())
        assert data["last_directory"] == "/my/music"

    def test_save_creates_file_if_missing(self, state, cfg_path):
        assert not cfg_path.exists()
        state.dir_path.set("/new/path")
        suite_config.save_app_state(state)
        assert cfg_path.exists()

    def test_save_preserves_unknown_keys(self, state, cfg_path):
        cfg_path.write_text(
            json.dumps({"custom_tool_window": "1024x768+0+0", "api_key": "secret123"})
        )
        state.dir_path.set("/new")
        state.palette_var.set("Green")
        suite_config.save_app_state(state)
        data = json.loads(cfg_path.read_text())
        assert data["custom_tool_window"] == "1024x768+0+0"
        assert data["api_key"] == "secret123"
        assert data["last_directory"] == "/new"
        assert data["palette"] == "Green"

    def test_save_load_round_trip(self, state, cfg_path):
        state.dir_path.set("/round/trip")
        suite_config.save_app_state(state)
        state2 = AppState()
        suite_config.load_app_state(state2)
        assert state2.dir_path.get() == "/round/trip"

    def test_save_empty_dir_path(self, state, cfg_path):
        state.dir_path.set("")
        suite_config.save_app_state(state)
        data = json.loads(cfg_path.read_text())
        assert data["last_directory"] == ""


# ===========================================================================
# suite_config.save_palette
# ===========================================================================


class TestSuiteConfigSavePalette:
    def test_save_palette_writes_palette_key(self, cfg_path):
        suite_config.save_palette("Teal")
        data = json.loads(cfg_path.read_text())
        assert data["palette"] == "Teal"

    def test_save_palette_creates_file_if_missing(self, cfg_path):
        assert not cfg_path.exists()
        suite_config.save_palette("Red")
        assert cfg_path.exists()

    def test_save_palette_preserves_other_keys(self, cfg_path):
        cfg_path.write_text(json.dumps({"last_directory": "/keep/me"}))
        suite_config.save_palette("Blue")
        data = json.loads(cfg_path.read_text())
        assert data["last_directory"] == "/keep/me"
        assert data["palette"] == "Blue"

    def test_save_palette_overwrites_existing_palette(self, cfg_path):
        cfg_path.write_text(json.dumps({"palette": "Green"}))
        suite_config.save_palette("Orange")
        data = json.loads(cfg_path.read_text())
        assert data["palette"] == "Orange"

    def test_save_palette_round_trip_via_load(self, cfg_path, root):
        suite_config.save_palette("Purple")
        state = AppState()
        suite_config.load_app_state(state)
        assert state.palette_var.get() == "Purple"


# ===========================================================================
# suite_config — cross-operation consistency
# ===========================================================================


class TestSuiteConfigCrossOp:
    def test_multiple_saves_do_not_corrupt_file(self, state, cfg_path):
        for path in ["/a", "/b", "/c"]:
            state.dir_path.set(path)
            suite_config.save_app_state(state)
        data = json.loads(cfg_path.read_text())
        assert data["last_directory"] == "/c"

    def test_save_then_palette_then_load_all_present(self, state, cfg_path):
        state.dir_path.set("/combo")
        suite_config.save_app_state(state)
        suite_config.save_palette("Crimson")

        state2 = AppState()
        suite_config.load_app_state(state2)
        assert state2.dir_path.get() == "/combo"
        assert state2.palette_var.get() == "Crimson"

    def test_load_does_not_raise_on_empty_json_object(self, state, cfg_path):
        cfg_path.write_text("{}")
        suite_config.load_app_state(state)
        assert state.dir_path.get() == ""

    def test_save_app_state_preserves_unknown_keys(self, state, cfg_path):
        cfg_path.write_text(
            json.dumps({"custom_tool_window": "1024x768+0+0", "api_key": "secret123"})
        )
        state.dir_path.set("/preserve")
        state.palette_var.set("Red")
        suite_config.save_app_state(state)
        data = json.loads(cfg_path.read_text())
        assert data["custom_tool_window"] == "1024x768+0+0"
        assert data["api_key"] == "secret123"
        assert data["last_directory"] == "/preserve"
        assert data["palette"] == "Red"


class TestCardSettingsPersistence:
    """Changed in 3.4.0: every card setting survives a save and a fresh state."""

    def test_values_save_and_restore_into_a_fresh_state(
        self, state, cfg_path, root
    ) -> None:
        # Changed in 4.1.0: W4-12 moved the Pitch / Time fields to the shared
        # tool store too, so this generic round trip uses Refinery keys that
        # stay nested.
        state.refinery_source.set("D:/source")
        state.refinery_output.set("D:/output")
        state.module_toggles["converter"].set(True)
        state.module_toggles["file_reorganizer"].set(True)

        suite_config.save_card_settings(state)
        fresh = AppState()
        suite_config.load_card_settings(fresh)

        assert fresh.refinery_source.get() == "D:/source"
        assert fresh.refinery_output.get() == "D:/output"
        assert fresh.module_toggles["converter"].get() is True
        assert fresh.module_toggles["file_reorganizer"].get() is True

    def test_missing_card_keys_keep_the_defaults(self, state, cfg_path, root) -> None:
        cfg_path.write_text(json.dumps({"card_settings": {"converter_quality": "low"}}))
        fresh = AppState()
        suite_config.load_card_settings(fresh)

        assert fresh.converter_quality.get() == "low"
        assert fresh.converter_output_format.get() == "mp3"
        assert fresh.file_reorg_output_dir.get() == ""

    def test_bad_types_are_ignored(self, state, cfg_path, root) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "converter_dither": "no",
                        "converter_quality": 3,
                        "module_toggles": {"converter": "yes"},
                    }
                }
            )
        )
        fresh = AppState()
        before_toggle = fresh.module_toggles["converter"].get()
        suite_config.load_card_settings(fresh)

        assert fresh.converter_dither.get() is True
        assert fresh.converter_quality.get() == "highest"
        assert fresh.module_toggles["converter"].get() is before_toggle

    def test_save_app_state_writes_the_card_settings(self, state, cfg_path) -> None:
        state.file_reorg_output_dir.set("/saved/with/state")
        suite_config.save_app_state(state)
        data = json.loads(cfg_path.read_text())

        assert "file_reorg_output_dir" not in data["card_settings"]


class TestEnrichRecursive:
    """The ENRICH tab's global scope reads the shared constant (Q-2 follow-up)."""

    def test_it_exists_and_starts_at_the_constant(self, state) -> None:
        from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

        assert hasattr(state, "enrich_recursive")
        assert state.enrich_recursive.get() is DEFAULT_RECURSIVE_SCAN


class TestRefineryRecursive:
    """The Refine tab's scope reads the shared constant (REC-3)."""

    def test_it_exists_and_starts_at_the_constant(self, state) -> None:
        from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

        assert hasattr(state, "refinery_recursive")
        assert state.refinery_recursive.get() is DEFAULT_RECURSIVE_SCAN


class TestLibraryStatisticsSharedPreferences:
    """Changed in 4.1.0: W4-9 gives Library Statistics one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from library_stats.utils import config as library_config

        suite_config._invalidate_cache()
        library_config.save_mode("Direct Scan")
        library_config.save_camelot(True)
        library_config.save_export_csv("D:/saved.csv")
        library_config.save_export_json("D:/saved.json")
        library_config.save_export_m3u("D:/saved.m3u")
        library_config.save_export_html("D:/saved.html")
        library_config.save_export_rekordbox("D:/saved.xml")

        fresh = AppState()

        assert fresh.library_stats_incremental.get() == "Direct Scan"
        assert fresh.library_stats_camelot.get() is True
        assert fresh.library_stats_export_csv.get() == "D:/saved.csv"
        assert fresh.library_stats_export_json.get() == "D:/saved.json"
        assert fresh.library_stats_export_m3u.get() == "D:/saved.m3u"
        assert fresh.library_stats_export_html.get() == "D:/saved.html"
        assert fresh.library_stats_export_rekordbox.get() == "D:/saved.xml"

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from library_stats.utils import config as library_config
        from master_driver.ui.cards import library_stats_card

        frame = tk.Frame(root)
        try:
            library_stats_card.build(frame, state)
            state.library_stats_incremental.set("Full Scan")
            state.library_stats_camelot.set(True)
            state.library_stats_export_csv.set("D:/card.csv")
            state.library_stats_export_json.set("D:/card.json")
            state.library_stats_export_m3u.set("D:/card.m3u")
            state.library_stats_export_html.set("D:/card.html")
            state.library_stats_export_rekordbox.set("D:/card.xml")
        finally:
            frame.destroy()

        assert library_config.load_mode() == "Full Scan"
        assert library_config.load_camelot() is True
        assert library_config.load_export_csv() == "D:/card.csv"
        assert library_config.load_export_json() == "D:/card.json"
        assert library_config.load_export_m3u() == "D:/card.m3u"
        assert library_config.load_export_html() == "D:/card.html"
        assert library_config.load_export_rekordbox() == "D:/card.xml"

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        state.library_stats_incremental.set("Full Scan")
        state.library_stats_camelot.set(True)
        state.library_stats_export_csv.set("D:/card.csv")
        state.library_stats_export_json.set("D:/card.json")
        state.library_stats_export_m3u.set("D:/card.m3u")
        state.library_stats_export_html.set("D:/card.html")
        state.library_stats_export_rekordbox.set("D:/card.xml")

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in (
            "library_stats_incremental",
            "library_stats_camelot",
            "library_stats_export_csv",
            "library_stats_export_json",
            "library_stats_export_m3u",
            "library_stats_export_html",
            "library_stats_export_rekordbox",
        ):
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "library_stats_incremental": "Direct Scan",
                        "library_stats_camelot": True,
                        "library_stats_export_csv": "D:/old.csv",
                        "library_stats_export_json": "D:/old.json",
                        "library_stats_export_m3u": "D:/old.m3u",
                        "library_stats_export_html": "D:/old.html",
                        "library_stats_export_rekordbox": "D:/old.xml",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.library_stats_incremental.get() == "Direct Scan"
        assert fresh.library_stats_camelot.get() is True
        assert fresh.library_stats_export_csv.get() == "D:/old.csv"
        assert fresh.library_stats_export_json.get() == "D:/old.json"
        assert fresh.library_stats_export_m3u.get() == "D:/old.m3u"
        assert fresh.library_stats_export_html.get() == "D:/old.html"
        assert fresh.library_stats_export_rekordbox.get() == "D:/old.xml"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["library_stats_incremental"] == "Direct Scan"
        assert data["library_stats_camelot"] is True
        assert data["library_stats_export_csv"] == "D:/old.csv"
        assert data["library_stats_export_json"] == "D:/old.json"
        assert data["library_stats_export_m3u"] == "D:/old.m3u"
        assert data["library_stats_export_html"] == "D:/old.html"
        assert data["library_stats_export_rekordbox"] == "D:/old.xml"
        assert "library_stats_incremental" not in data.get("card_settings", {})


class TestChannelToolsSharedPreferences:
    """Changed in 4.1.0: the window and card share one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from channel_tools.utils import config as channel_config

        suite_config._invalidate_cache()
        channel_config.save_operation("width")
        channel_config.save_recursive(True)
        channel_config.save_width("150")
        channel_config.save_source_channel("right")
        channel_config.save_invert_target("left")

        fresh = AppState()

        assert fresh.channel_tools_operation.get() == "width"
        assert fresh.channel_tools_recursive.get() is True
        assert fresh.channel_tools_width.get() == "150"
        assert fresh.channel_tools_source_channel.get() == "right"
        assert fresh.channel_tools_invert.get() == "left"

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from channel_tools.utils import config as channel_config
        from master_driver.ui.cards import channel_tools_card

        frame = tk.Frame(root)
        try:
            channel_tools_card.build(frame, state)
            state.channel_tools_operation.set("dual_mono")
            state.channel_tools_width.set("150")
            state.channel_tools_source_channel.set("right")
            state.channel_tools_invert.set("left")
            state.channel_tools_recursive.set(True)
        finally:
            frame.destroy()

        assert channel_config.load_operation() == "dual_mono"
        assert channel_config.load_width() == "150"
        assert channel_config.load_source_channel() == "right"
        assert channel_config.load_invert_target() == "left"
        assert channel_config.load_recursive() is True

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        state.channel_tools_operation.set("width")
        state.channel_tools_width.set("150")
        state.channel_tools_source_channel.set("right")
        state.channel_tools_invert.set("left")
        state.channel_tools_recursive.set(True)

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in (
            "channel_tools_operation",
            "channel_tools_width",
            "channel_tools_source_channel",
            "channel_tools_invert",
            "channel_tools_recursive",
        ):
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "channel_tools_operation": "dual_mono",
                        "channel_tools_width": "150",
                        "channel_tools_source_channel": "right",
                        "channel_tools_invert": "left",
                        "channel_tools_recursive": True,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.channel_tools_operation.get() == "dual_mono"
        assert fresh.channel_tools_width.get() == "150"
        assert fresh.channel_tools_source_channel.get() == "right"
        assert fresh.channel_tools_invert.get() == "left"
        assert fresh.channel_tools_recursive.get() is True


class TestTrackSplitterSharedPreferences:
    """Changed in 4.1.0: W2-1 gives Track Splitter one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from track_splitter.utils import config as track_config

        suite_config._invalidate_cache()
        track_config.save_output_dir("D:/Split")
        track_config.save_min_silence("900")
        track_config.save_silence_db("-40")
        track_config.save_min_track("3000")
        track_config.save_boundary("end")
        track_config.save_naming("{track} - {title}")
        track_config.save_cue(False)

        fresh = AppState()

        assert fresh.track_splitter_output_dir.get() == "D:/Split"
        assert fresh.track_splitter_min_silence.get() == "900"
        assert fresh.track_splitter_silence_db.get() == "-40"
        assert fresh.track_splitter_min_track.get() == "3000"
        assert fresh.track_splitter_boundary.get() == "end"
        assert fresh.track_splitter_naming.get() == "{track} - {title}"
        assert fresh.track_splitter_cue.get() is False

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from master_driver.ui.cards import track_splitter_card
        from track_splitter.utils import config as track_config

        frame = tk.Frame(root)
        try:
            track_splitter_card.build(frame, state)
            state.track_splitter_output_dir.set("D:/Split")
            state.track_splitter_min_silence.set("900")
            state.track_splitter_silence_db.set("-40")
            state.track_splitter_min_track.set("3000")
            state.track_splitter_boundary.set("end")
            state.track_splitter_naming.set("{track} - {title}")
            state.track_splitter_cue.set(False)
        finally:
            frame.destroy()

        assert track_config.load_output_dir() == "D:/Split"
        assert track_config.load_min_silence() == "900"
        assert track_config.load_silence_db() == "-40"
        assert track_config.load_min_track() == "3000"
        assert track_config.load_boundary() == "end"
        assert track_config.load_naming() == "{track} - {title}"
        assert track_config.load_cue() is False

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        state.track_splitter_output_dir.set("D:/Split")
        state.track_splitter_min_silence.set("900")
        state.track_splitter_silence_db.set("-40")
        state.track_splitter_min_track.set("3000")
        state.track_splitter_boundary.set("end")
        state.track_splitter_naming.set("{track} - {title}")
        state.track_splitter_cue.set(False)

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in (
            "track_splitter_output_dir",
            "track_splitter_min_silence",
            "track_splitter_silence_db",
            "track_splitter_min_track",
            "track_splitter_boundary",
            "track_splitter_naming",
            "track_splitter_cue",
        ):
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "track_splitter_output_dir": "D:/Old",
                        "track_splitter_min_silence": "900",
                        "track_splitter_silence_db": "-40",
                        "track_splitter_min_track": "3000",
                        "track_splitter_boundary": "start",
                        "track_splitter_naming": "{track} - {title}",
                        "track_splitter_cue": False,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.track_splitter_output_dir.get() == "D:/Old"
        assert fresh.track_splitter_min_silence.get() == "900"
        assert fresh.track_splitter_silence_db.get() == "-40"
        assert fresh.track_splitter_min_track.get() == "3000"
        assert fresh.track_splitter_boundary.get() == "start"
        assert fresh.track_splitter_naming.get() == "{track} - {title}"
        assert fresh.track_splitter_cue.get() is False


# Changed in 2.6.0: key_duration reads the shared analysis window (D140).


class TestConverterSharedPreferences:
    """Changed in 4.1.0: the audit gives the converter one shared store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from music_format_converter.utils import config as converter_config

        converter_config.save_output_dir("D:/Out")
        converter_config.save_output_format("flac")
        converter_config.save_overwrite("ask")
        converter_config.save_copy_stream(True)
        converter_config.save_quality("medium")
        converter_config.save_rate_mode("vbr")
        converter_config.save_bitrate("320")
        converter_config.save_sample_rate("48000")
        converter_config.save_resampler("swr")
        converter_config.save_bit_depth("24")
        converter_config.save_delete_originals(True)
        converter_config.save_normalize_mp3(True)
        converter_config.save_target_lufs("-14.5")
        converter_config.save_dither(False)
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.converter_output_dir.get() == "D:/Out"
        assert fresh.converter_output_format.get() == "flac"
        assert fresh.converter_overwrite.get() == "replace"
        assert fresh.converter_copy_stream.get() is True
        assert fresh.converter_quality.get() == "medium"
        assert fresh.converter_rate_mode.get() == "vbr"
        assert fresh.converter_bitrate_kbps.get() == "320"
        assert fresh.converter_sample_rate.get() == "48000"
        assert fresh.converter_resampler.get() == "swr"
        assert fresh.converter_bit_depth.get() == "24"
        assert fresh.converter_delete_originals.get() is True
        assert fresh.converter_normalize_mp3.get() is True
        assert fresh.converter_target_lufs.get() == "-14.5"
        assert fresh.converter_dither.get() is False

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from master_driver.ui.cards import converter_card
        from music_format_converter.utils import config as converter_config

        frame = tk.Frame(root)
        try:
            converter_card.build(frame, state, on_browse_output=lambda: None)
            state.converter_output_dir.set("D:/Out")
            state.converter_output_format.set("flac")
            state.converter_overwrite.set("skip")
            state.converter_copy_stream.set(True)
            state.converter_quality.set("medium")
            state.converter_rate_mode.set("vbr")
            state.converter_bitrate_kbps.set("320")
            state.converter_sample_rate.set("48000")
            state.converter_resampler.set("swr")
            state.converter_bit_depth.set("24")
            state.converter_delete_originals.set(True)
            state.converter_normalize_mp3.set(True)
            state.converter_target_lufs.set("-14.5")
            state.converter_dither.set(False)
        finally:
            frame.destroy()

        assert converter_config.load_output_dir() == "D:/Out"
        assert converter_config.load_output_format() == "flac"
        assert converter_config.load_overwrite() == "skip"
        assert converter_config.load_copy_stream() is True
        assert converter_config.load_quality() == "medium"
        assert converter_config.load_rate_mode() == "vbr"
        assert converter_config.load_bitrate() == "320"
        assert converter_config.load_sample_rate() == "48000"
        assert converter_config.load_resampler() == "swr"
        assert converter_config.load_bit_depth() == "24"
        assert converter_config.load_delete_originals() is True
        assert converter_config.load_normalize_mp3() is True
        assert converter_config.load_target_lufs() == -14.5
        assert converter_config.load_dither() is False

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        from music_format_converter.core import parameters as converter_parameters

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        for key in converter_parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "converter_output_format": "ogg",
                        "converter_overwrite": "ask",
                        "converter_target_lufs": "-18.0",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.converter_output_format.get() == "ogg"
        assert fresh.converter_overwrite.get() == "replace"
        assert fresh.converter_target_lufs.get() == "-18.0"


class TestFileReorganizerSharedPreferences:
    """Changed in 4.1.0: W2-2 gives File Reorganizer one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from file_reorganizer.utils import config as reorg_config

        suite_config._invalidate_cache()
        reorg_config.save_dest_dir("D:/Out")
        reorg_config.save_action("move")
        reorg_config.save_specific_pattern("A/%album%\nB/%artist%")
        reorg_config.save_various_pattern("Various/%album%")

        fresh = AppState()

        assert fresh.file_reorg_output_dir.get() == "D:/Out"
        assert fresh.file_reorg_action.get() == "move"
        assert fresh.file_reorg_specific_pattern.get() == "A/%album%\nB/%artist%"
        assert fresh.file_reorg_various_pattern.get() == "Various/%album%"

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from file_reorganizer.utils import config as reorg_config
        from master_driver.ui.cards import file_reorganizer_card

        frame = tk.Frame(root)
        try:
            file_reorganizer_card.build(frame, state)
            state.file_reorg_output_dir.set("D:/Out")
            state.file_reorg_action.set("move")
            state.file_reorg_specific_pattern.set("A/%album%\nB/%artist%")
            state.file_reorg_various_pattern.set("Various/%album%")
        finally:
            frame.destroy()

        assert reorg_config.load_dest_dir() == "D:/Out"
        assert reorg_config.load_action() == "move"
        assert reorg_config.load_specific_pattern() == "A/%album%\nB/%artist%"
        assert reorg_config.load_various_pattern() == "Various/%album%"

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        state.file_reorg_output_dir.set("D:/Out")
        state.file_reorg_action.set("move")
        state.file_reorg_specific_pattern.set("sp")
        state.file_reorg_various_pattern.set("va")

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in (
            "file_reorg_output_dir",
            "file_reorg_action",
            "file_reorg_specific_pattern",
            "file_reorg_various_pattern",
        ):
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "file_reorg_output_dir": "D:/Old",
                        "file_reorg_action": "move",
                        "file_reorg_specific_pattern": "old sp",
                        "file_reorg_various_pattern": "old va",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.file_reorg_output_dir.get() == "D:/Old"
        assert fresh.file_reorg_action.get() == "move"
        assert fresh.file_reorg_specific_pattern.get() == "old sp"
        assert fresh.file_reorg_various_pattern.get() == "old va"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["file_reorganizer_dest_dir"] == "D:/Old"
        assert data["file_reorganizer_action"] == "move"
        assert data["file_reorganizer_specific_pattern"] == "old sp"
        assert data["file_reorganizer_various_pattern"] == "old va"
        for key in (
            "file_reorg_output_dir",
            "file_reorg_action",
            "file_reorg_specific_pattern",
            "file_reorg_various_pattern",
        ):
            assert key not in data["card_settings"]


class TestCdRipperSharedPreferences:
    """Changed in 4.1.0: W2-3 gives CD Ripper one saved store (D3)."""

    _KEYS = (
        "cd_ripper_output_dir",
        "cd_ripper_format",
        "cd_ripper_quality",
        "cd_ripper_verify",
        "cd_ripper_read_mode",
        "cd_ripper_read_attempts",
        "cd_ripper_test_and_copy",
        "cd_ripper_tracks",
        "cd_ripper_cue",
    )

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from cd_ripper.core import cd_ripper_config

        suite_config._invalidate_cache()
        cd_ripper_config.set_output_dir("D:/Rips")
        cd_ripper_config.save_format("mp3")
        cd_ripper_config.save_quality("VBR V2")
        cd_ripper_config.save_verify("accuraterip")
        cd_ripper_config.save_read_mode("paranoid")
        cd_ripper_config.save_read_attempts("6")
        cd_ripper_config.save_test_and_copy(True)
        cd_ripper_config.save_tracks("1,3")
        cd_ripper_config.save_cue(True)

        fresh = AppState()

        assert fresh.cd_ripper_output_dir.get() == "D:/Rips"
        assert fresh.cd_ripper_format.get() == "mp3"
        assert fresh.cd_ripper_quality.get() == "VBR V2"
        assert fresh.cd_ripper_verify.get() == "accuraterip"
        assert fresh.cd_ripper_read_mode.get() == "paranoid"
        assert fresh.cd_ripper_read_attempts.get() == "6"
        assert fresh.cd_ripper_test_and_copy.get() is True
        assert fresh.cd_ripper_tracks.get() == "1,3"
        assert fresh.cd_ripper_cue.get() is True

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from cd_ripper.core import cd_ripper_config
        from master_driver.ui.cards import cd_ripper_card

        frame = tk.Frame(root)
        try:
            cd_ripper_card.build(frame, state)
            state.cd_ripper_output_dir.set("D:/Rips")
            state.cd_ripper_format.set("mp3")
            state.cd_ripper_quality.set("VBR V2")
            state.cd_ripper_verify.set("accuraterip")
            state.cd_ripper_read_mode.set("paranoid")
            state.cd_ripper_read_attempts.set("6")
            state.cd_ripper_test_and_copy.set(True)
            state.cd_ripper_tracks.set("1,3")
            state.cd_ripper_cue.set(True)
        finally:
            frame.destroy()

        assert cd_ripper_config.get_output_dir() == "D:/Rips"
        assert cd_ripper_config.load_format() == "mp3"
        assert cd_ripper_config.load_quality() == "VBR V2"
        assert cd_ripper_config.load_verify() == "accuraterip"
        assert cd_ripper_config.load_read_mode() == "paranoid"
        assert cd_ripper_config.load_read_attempts() == "6"
        assert cd_ripper_config.load_test_and_copy() is True
        assert cd_ripper_config.load_tracks() == "1,3"
        assert cd_ripper_config.load_cue() is True

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        state.cd_ripper_output_dir.set("D:/Rips")
        state.cd_ripper_format.set("mp3")
        state.cd_ripper_quality.set("VBR V2")
        state.cd_ripper_verify.set("accuraterip")
        state.cd_ripper_read_mode.set("paranoid")
        state.cd_ripper_read_attempts.set("6")
        state.cd_ripper_test_and_copy.set(True)
        state.cd_ripper_tracks.set("1,3")
        state.cd_ripper_cue.set(True)

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in self._KEYS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "cd_ripper_output_dir": "D:/Old",
                        "cd_ripper_format": "mp3",
                        "cd_ripper_quality": "VBR V2",
                        "cd_ripper_verify": "accuraterip",
                        "cd_ripper_read_mode": "paranoid",
                        "cd_ripper_read_attempts": "6",
                        "cd_ripper_test_and_copy": True,
                        "cd_ripper_tracks": "2,4",
                        "cd_ripper_cue": True,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.cd_ripper_output_dir.get() == "D:/Old"
        assert fresh.cd_ripper_format.get() == "mp3"
        assert fresh.cd_ripper_quality.get() == "VBR V2"
        assert fresh.cd_ripper_verify.get() == "accuraterip"
        assert fresh.cd_ripper_read_mode.get() == "paranoid"
        assert fresh.cd_ripper_read_attempts.get() == "6"
        assert fresh.cd_ripper_test_and_copy.get() is True
        assert fresh.cd_ripper_tracks.get() == "2,4"
        assert fresh.cd_ripper_cue.get() is True

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["cd_ripper_output_dir"] == "D:/Old"
        assert data["cd_ripper_format"] == "mp3"
        assert data["cd_ripper_quality"] == "VBR V2"
        assert data["cd_ripper_verify"] == "accuraterip"
        assert data["cd_ripper_read_mode"] == "paranoid"
        assert data["cd_ripper_read_attempts"] == "6"
        assert data["cd_ripper_test_and_copy"] is True
        assert data["cd_ripper_tracks"] == "2,4"
        assert data["cd_ripper_cue"] is True
        for key in self._KEYS:
            assert key not in data["card_settings"]


class TestFingerprinterSharedPreferences:
    """Changed in 4.1.0: W2-6 gives the Audio Fingerprinter one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from audio_fingerprinter.utils import prefs as fp_prefs

        suite_config._invalidate_cache()
        fp_prefs.save_mbid_region("gb")
        fp_prefs.save_recursive(True)
        fp_prefs.save_max_length("180")

        fresh = AppState()

        assert fresh.fingerprinter_mbid_region.get() == "GB"
        assert fresh.fingerprinter_recursive.get() is True
        assert fresh.fingerprinter_max_length.get() == "180"

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from audio_fingerprinter.utils import prefs as fp_prefs
        from master_driver.ui.cards import fingerprinter_card

        frame = tk.Frame(root)
        try:
            fingerprinter_card.build(frame, state)
            state.fingerprinter_mbid_region.set("gb")
            state.fingerprinter_recursive.set(True)
            state.fingerprinter_max_length.set("180")
        finally:
            frame.destroy()

        assert fp_prefs.load_mbid_region() == "GB"
        assert fp_prefs.load_recursive() is True
        assert fp_prefs.load_max_length() == "180"

    def test_all_twelve_window_values_seed_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from audio_fingerprinter.utils import prefs as fp_prefs

        fp_prefs.save_fpcalc("C:/Tools/fpcalc.exe")
        fp_prefs.save_lookup(False)
        fp_prefs.save_write_tags(True)
        fp_prefs.save_write_mbids(True)
        fp_prefs.save_musicbrainz(True)
        fp_prefs.save_write_isrc(True)
        fp_prefs.save_submit_isrc(True)
        fp_prefs.save_album_mode(True)
        fp_prefs.save_threshold("0.75")
        fp_prefs.save_mbid_region("GB")
        fp_prefs.save_recursive(True)
        fp_prefs.save_max_length("180")
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.fingerprinter_fpcalc.get() == "C:/Tools/fpcalc.exe"
        assert fresh.fingerprinter_lookup.get() is False
        assert fresh.fingerprinter_write_tags.get() is True
        assert fresh.fingerprinter_write_mbids.get() is True
        assert fresh.fingerprinter_musicbrainz.get() is True
        assert fresh.fingerprinter_write_isrc.get() is True
        assert fresh.fingerprinter_submit_isrc.get() is True
        assert fresh.fingerprinter_album_mode.get() is True
        assert fresh.fingerprinter_threshold.get() == "0.75"
        assert fresh.fingerprinter_mbid_region.get() == "GB"
        assert fresh.fingerprinter_recursive.get() is True
        assert fresh.fingerprinter_max_length.get() == "180"

    def test_a_card_change_saves_all_twelve_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from audio_fingerprinter.utils import prefs as fp_prefs
        from master_driver.ui.cards import fingerprinter_card

        frame = tk.Frame(root)
        try:
            fingerprinter_card.build(frame, state)
            state.fingerprinter_fpcalc.set("C:/Tools/fpcalc.exe")
            state.fingerprinter_lookup.set(False)
            state.fingerprinter_write_tags.set(True)
            state.fingerprinter_write_mbids.set(True)
            state.fingerprinter_musicbrainz.set(True)
            state.fingerprinter_write_isrc.set(True)
            state.fingerprinter_submit_isrc.set(True)
            state.fingerprinter_album_mode.set(True)
            state.fingerprinter_threshold.set("0.75")
            state.fingerprinter_mbid_region.set("gb")
            state.fingerprinter_recursive.set(True)
            state.fingerprinter_max_length.set("180")
        finally:
            frame.destroy()

        assert fp_prefs.load_fpcalc() == "C:/Tools/fpcalc.exe"
        assert fp_prefs.load_lookup() is False
        assert fp_prefs.load_write_tags() is True
        assert fp_prefs.load_write_mbids() is True
        assert fp_prefs.load_musicbrainz() is True
        assert fp_prefs.load_write_isrc() is True
        assert fp_prefs.load_submit_isrc() is True
        assert fp_prefs.load_album_mode() is True
        assert fp_prefs.load_threshold() == "0.75"
        assert fp_prefs.load_mbid_region() == "GB"
        assert fp_prefs.load_recursive() is True
        assert fp_prefs.load_max_length() == "180"

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        state.fingerprinter_mbid_region.set("GB")
        state.fingerprinter_recursive.set(True)
        state.fingerprinter_max_length.set("180")
        state.fingerprinter_api_key.set("secret")
        state.fingerprinter_submit_isrc.set(True)
        state.fingerprinter_album_mode.set(True)

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        from audio_fingerprinter.core import parameters as fp_parameters

        for key in ("fingerprinter_api_key", *fp_parameters.EXTERNAL_CARD_SETTINGS):
            assert key not in data.get("card_settings", {})

    def test_old_plaintext_card_api_key_moves_to_the_encrypted_store(
        self, cfg_path, monkeypatch
    ) -> None:
        from audio_fingerprinter.utils import api_key as fp_api_key

        monkeypatch.setattr(fp_api_key, "CONFIG_PATH", cfg_path)
        monkeypatch.delenv(fp_api_key.ENV_VAR, raising=False)
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "fingerprinter_api_key": "old-key",
                        "fingerprinter_write_tags": True,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.fingerprinter_api_key.get() == ""
        assert fp_api_key.load_api_key() == "old-key"
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["acoustid_api_key"]
        assert data["acoustid_api_key"] != "old-key"
        assert data["card_settings"] == {"fingerprinter_write_tags": True}

    def test_existing_encrypted_key_wins_over_old_plaintext(
        self, cfg_path, monkeypatch
    ) -> None:
        from audio_fingerprinter.utils import api_key as fp_api_key

        monkeypatch.setattr(fp_api_key, "CONFIG_PATH", cfg_path)
        monkeypatch.delenv(fp_api_key.ENV_VAR, raising=False)
        suite_config._invalidate_cache()
        fp_api_key.save_api_key("new-key")
        suite_config.save_value("card_settings", {"fingerprinter_api_key": "old-key"})

        fresh = AppState()

        assert fresh.fingerprinter_api_key.get() == ""
        assert fp_api_key.load_api_key() == "new-key"
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert "fingerprinter_api_key" not in data["card_settings"]

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "fingerprinter_mbid_region": "GB",
                        "fingerprinter_recursive": True,
                        "fingerprinter_max_length": "121",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.fingerprinter_mbid_region.get() == "GB"
        assert fresh.fingerprinter_recursive.get() is True
        assert fresh.fingerprinter_max_length.get() == "120"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["mbid_region"] == "GB"
        assert data["fingerprinter_recursive"] is True
        assert data["fingerprinter_max_length"] == "120"
        for key in (
            "fingerprinter_mbid_region",
            "fingerprinter_recursive",
            "fingerprinter_max_length",
        ):
            assert key not in data["card_settings"]

    def test_legacy_rounded_max_length_opens_the_card_at_120(
        self, cfg_path, root
    ) -> None:
        import tkinter as tk

        from master_driver.ui.cards import fingerprinter_card

        cfg_path.write_text(
            json.dumps({"card_settings": {"fingerprinter_max_length": "121"}}),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()
        fresh = AppState()
        suite_config.load_card_settings(fresh)
        frame = tk.Frame(root)
        try:
            fingerprinter_card.build(frame, fresh)
            assert fresh.fingerprinter_max_length.get() == "120"
        finally:
            frame.destroy()

    def test_a_new_choice_of_121_survives_a_restart(self, cfg_path) -> None:
        from audio_fingerprinter.utils import prefs as fp_prefs

        fp_prefs.save_max_length("121")
        fresh = AppState()
        suite_config.load_card_settings(fresh)

        assert fresh.fingerprinter_max_length.get() == "121"


class TestAlbumArtNormalizerSharedPreferences:
    """Changed in 4.1.0: W2-4 gives Album Art Normalizer one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from album_art_normalizer.utils import config as art_config

        suite_config._invalidate_cache()
        art_config.save_size("1200")
        art_config.save_recursive(True)

        fresh = AppState()

        assert fresh.art_normalizer_size.get() == "1200"
        assert fresh.art_normalizer_recursive.get() is True

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from album_art_normalizer.utils import config as art_config
        from master_driver.ui.cards import album_art_normalizer_card

        frame = tk.Frame(root)
        try:
            album_art_normalizer_card.build(frame, state)
            state.art_normalizer_size.set("1200")
            state.art_normalizer_recursive.set(True)
        finally:
            frame.destroy()

        assert art_config.load_size() == "1200"
        assert art_config.load_recursive() is True

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        state.art_normalizer_size.set("1200")
        state.art_normalizer_recursive.set(True)

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in ("art_normalizer_size", "art_normalizer_recursive"):
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "art_normalizer_size": "1200",
                        "art_normalizer_recursive": True,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.art_normalizer_size.get() == "1200"
        assert fresh.art_normalizer_recursive.get() is True

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["art_normalizer_size"] == "1200"
        assert data["art_normalizer_recursive"] is True
        for key in ("art_normalizer_size", "art_normalizer_recursive"):
            assert key not in data["card_settings"]


class TestScrubberSharedPreferences:
    """Changed in 4.1.0: W3-1 gives Metadata Scrubber one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from metadata_scrubber.utils import config as scrubber_config

        suite_config._invalidate_cache()
        scrubber_config.save_recursive(True)
        scrubber_config.save_preserve_lyrics(False)
        scrubber_config.save_preserve_album_artist(False)
        scrubber_config.save_preserve_embedded_art(False)

        fresh = AppState()

        assert fresh.scrubber_recursive.get() is True
        assert fresh.scrubber_preserve_lyrics.get() is False
        assert fresh.scrubber_preserve_album_artist.get() is False
        assert fresh.scrubber_preserve_embedded_art.get() is False

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from master_driver.ui.cards import scrubber_card
        from metadata_scrubber.utils import config as scrubber_config

        frame = tk.Frame(root)
        try:
            scrubber_card.build(frame, state)
            state.scrubber_recursive.set(True)
            state.scrubber_preserve_lyrics.set(False)
            state.scrubber_preserve_album_artist.set(False)
            state.scrubber_preserve_embedded_art.set(False)
        finally:
            frame.destroy()

        assert scrubber_config.load_recursive() is True
        assert scrubber_config.load_preserve_lyrics() is False
        assert scrubber_config.load_preserve_album_artist() is False
        assert scrubber_config.load_preserve_embedded_art() is False

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        from metadata_scrubber.core import parameters

        state.scrubber_recursive.set(True)
        state.scrubber_preserve_lyrics.set(False)
        state.scrubber_preserve_album_artist.set(False)
        state.scrubber_preserve_embedded_art.set(False)

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "scrubber_recursive": True,
                        "scrubber_preserve_lyrics": False,
                        "scrubber_preserve_album_artist": False,
                        "scrubber_preserve_embedded_art": False,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.scrubber_recursive.get() is True
        assert fresh.scrubber_preserve_lyrics.get() is False
        assert fresh.scrubber_preserve_album_artist.get() is False
        assert fresh.scrubber_preserve_embedded_art.get() is False

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["metadata_scrubber_recursive"] is True
        assert data["metadata_scrubber_preserve_lyrics"] is False
        assert data["metadata_scrubber_preserve_album_artist"] is False
        assert data["metadata_scrubber_preserve_embedded_art"] is False
        for key in (
            "scrubber_recursive",
            "scrubber_preserve_lyrics",
            "scrubber_preserve_album_artist",
            "scrubber_preserve_embedded_art",
        ):
            assert key not in data["card_settings"]


class TestReplayGainSharedPreferences:
    """Changed in 4.1.0: W3-2 gives ReplayGain Analyzer one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from replaygain_analyzer.utils import config as replaygain_config

        suite_config._invalidate_cache()
        replaygain_config.save_recursive(True)
        replaygain_config.save_target_lufs("-23.0")
        replaygain_config.save_tag_mode("r128")
        replaygain_config.save_apply_lossless_gain(True)

        fresh = AppState()

        assert fresh.rg_recursive.get() is True
        assert fresh.rg_lufs.get() == "-23.0"
        assert fresh.rg_tag_mode.get() == "r128"
        assert fresh.rg_apply_gain.get() is True

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from master_driver.ui.cards import replaygain_card
        from replaygain_analyzer.utils import config as replaygain_config

        frame = tk.Frame(root)
        try:
            replaygain_card.build(frame, state)
            state.rg_recursive.set(True)
            state.rg_lufs.set("-23.0")
            state.rg_tag_mode.set("r128")
            state.rg_apply_gain.set(True)
        finally:
            frame.destroy()

        assert replaygain_config.load_recursive() is True
        assert replaygain_config.load_target_lufs() == "-23.0"
        assert replaygain_config.load_tag_mode() == "r128"
        assert replaygain_config.load_apply_lossless_gain() is True

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        from replaygain_analyzer.core import parameters

        state.rg_recursive.set(True)
        state.rg_lufs.set("-23.0")
        state.rg_tag_mode.set("r128")
        state.rg_apply_gain.set(True)

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "rg_recursive": True,
                        "rg_lufs": "-23.0",
                        "rg_tag_mode": "r128",
                        "rg_apply_gain": True,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.rg_recursive.get() is True
        assert fresh.rg_lufs.get() == "-23.0"
        assert fresh.rg_tag_mode.get() == "r128"
        assert fresh.rg_apply_gain.get() is True

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["replaygain_recursive"] is True
        assert data["replaygain_target_lufs"] == "-23.0"
        assert data["replaygain_tag_mode"] == "r128"
        assert data["replaygain_apply_gain"] is True
        for key in ("rg_recursive", "rg_lufs", "rg_tag_mode", "rg_apply_gain"):
            assert key not in data["card_settings"]


class TestGenreSyncSharedPreferences:
    """Changed in 4.1.0: W3-10 gives Genre Sync one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from genre_sync.utils import config as genre_sync_config

        suite_config._invalidate_cache()
        genre_sync_config.save_recursive(True)

        fresh = AppState()

        assert fresh.genre_sync_recursive.get() is True

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from genre_sync.utils import config as genre_sync_config
        from master_driver.ui.cards import genre_sync_card

        frame = tk.Frame(root)
        try:
            genre_sync_card.build(frame, state)
            state.genre_sync_recursive.set(True)
        finally:
            frame.destroy()

        assert genre_sync_config.load_recursive() is True

    def test_card_settings_do_not_store_the_shared_key(self, state, cfg_path) -> None:
        from genre_sync.core import parameters

        state.genre_sync_recursive.set(True)

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_value_is_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps({"card_settings": {"genre_sync_recursive": True}}),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.genre_sync_recursive.get() is True

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["genre_sync_recursive"] is True
        assert "genre_sync_recursive" not in data["card_settings"]


class TestASXSharedPreferences:
    """Changed in 4.1.0: W4-14 gives ASX Playlist Extractor one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from asx_extractor.utils import config as asx_config

        suite_config._invalidate_cache()
        asx_config.save_recursive(True)

        fresh = AppState()

        assert fresh.asx_recursive.get() is True

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from asx_extractor.utils import config as asx_config
        from master_driver.ui.cards import asx_card

        frame = tk.Frame(root)
        try:
            asx_card.build(frame, state)
            state.asx_recursive.set(True)
        finally:
            frame.destroy()

        assert asx_config.load_recursive() is True

    def test_card_settings_do_not_store_the_shared_key(self, state, cfg_path) -> None:
        from asx_extractor.core import parameters

        state.asx_recursive.set(True)

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_value_is_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps({"card_settings": {"asx_recursive": True}}),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.asx_recursive.get() is True

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["asx_recursive"] is True
        assert "asx_recursive" not in data["card_settings"]

    def test_the_scope_is_declared_external_with_its_alias(self) -> None:
        from asx_extractor.core import parameters

        assert set(parameters.EXTERNAL_CARD_SETTINGS) <= set(
            AppState.external_card_setting_names
        )
        for name in parameters.EXTERNAL_CARD_SETTINGS:
            assert AppState.external_card_setting_aliases[name] == name


class TestAlbumGenreSharedPreferences:
    """Changed in 4.1.0: W3-3 gives Album Genre Tagger one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from album_genre_tagger.utils import config as album_genre_config

        suite_config._invalidate_cache()
        album_genre_config.save_recursive(True)
        album_genre_config.save_min_coverage(75)

        fresh = AppState()

        assert fresh.album_genre_recursive.get() is True
        assert fresh.album_genre_coverage.get() == "75"

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from album_genre_tagger.utils import config as album_genre_config
        from master_driver.ui.cards import album_genre_card

        frame = tk.Frame(root)
        try:
            album_genre_card.build(frame, state)
            state.album_genre_recursive.set(True)
            state.album_genre_coverage.set("75")
        finally:
            frame.destroy()

        assert album_genre_config.load_recursive() is True
        assert album_genre_config.load_min_coverage() == "75"

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        from album_genre_tagger.core import parameters

        state.album_genre_recursive.set(True)
        state.album_genre_coverage.set("75")

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "album_genre_recursive": True,
                        "album_genre_coverage": "75",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.album_genre_recursive.get() is True
        assert fresh.album_genre_coverage.get() == "75"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["album_genre_recursive"] is True
        assert data["album_genre_coverage"] == "75"
        for key in ("album_genre_recursive", "album_genre_coverage"):
            assert key not in data["card_settings"]


class TestAlbumArtSyncSharedPreferences:
    """Changed in 4.1.0: W3-4 gives Album Art Sync one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from album_art_sync.utils import config as album_art_sync_config

        suite_config._invalidate_cache()
        album_art_sync_config.save_recursive(True)
        album_art_sync_config.save_embed_size("1200")
        album_art_sync_config.save_min_dimension("800")
        album_art_sync_config.save_match_threshold("0.90")
        album_art_sync_config.save_purge(False)

        fresh = AppState()

        assert fresh.art_sync_recursive.get() is True
        assert fresh.art_res.get() == "1200"
        assert fresh.art_min_dim.get() == "800"
        assert fresh.art_match_threshold.get() == "0.90"
        assert fresh.art_purge.get() is False

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from album_art_sync.utils import config as album_art_sync_config
        from master_driver.ui.cards import art_card

        frame = tk.Frame(root)
        try:
            art_card.build(frame, state)
            state.art_sync_recursive.set(True)
            state.art_res.set("1200")
            state.art_min_dim.set("800")
            state.art_match_threshold.set("0.90")
            state.art_purge.set(False)
        finally:
            frame.destroy()

        assert album_art_sync_config.load_recursive() is True
        assert album_art_sync_config.load_embed_size() == "1200"
        assert album_art_sync_config.load_min_dimension() == "800"
        assert album_art_sync_config.load_match_threshold() == "0.90"
        assert album_art_sync_config.load_purge() is False

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        from album_art_sync.core import parameters

        state.art_sync_recursive.set(True)
        state.art_res.set("1200")
        state.art_min_dim.set("800")
        state.art_match_threshold.set("0.90")
        state.art_purge.set(False)

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "art_sync_recursive": True,
                        "art_res": "1200",
                        "art_min_dim": "800",
                        "art_match_threshold": "0.90",
                        "art_purge": False,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.art_sync_recursive.get() is True
        assert fresh.art_res.get() == "1200"
        assert fresh.art_min_dim.get() == "800"
        assert fresh.art_match_threshold.get() == "0.90"
        assert fresh.art_purge.get() is False

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["album_art_sync_recursive"] is True
        assert data["album_art_sync_embed_size"] == "1200"
        assert data["album_art_sync_min_dimension"] == "800"
        assert data["album_art_sync_match_threshold"] == "0.90"
        assert data["album_art_sync_purge"] is False
        for key in (
            "art_sync_recursive",
            "art_res",
            "art_min_dim",
            "art_match_threshold",
            "art_purge",
        ):
            assert key not in data["card_settings"]


class TestBPMSharedPreferences:
    """Changed in 4.1.0: W3-5 gives BPM Analyzer one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from bpm_analyzer.utils import config as bpm_config

        suite_config._invalidate_cache()
        bpm_config.save_recursive(True)
        bpm_config.save_bpm_min("60")
        bpm_config.save_bpm_max("200")
        bpm_config.save_duration("50")
        bpm_config.save_parallel(True)
        bpm_config.save_workers("2")

        fresh = AppState()

        assert fresh.bpm_recursive.get() is True
        assert fresh.bpm_range_min.get() == "60"
        assert fresh.bpm_range_max.get() == "200"
        assert fresh.bpm_duration.get() == "50"
        assert fresh.bpm_parallel.get() is True
        assert fresh.bpm_workers.get() == "2"

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from bpm_analyzer.utils import config as bpm_config
        from master_driver.ui.cards import bpm_card

        frame = tk.Frame(root)
        try:
            bpm_card.build(frame, state)
            state.bpm_recursive.set(True)
            state.bpm_range_min.set("60")
            state.bpm_range_max.set("200")
            state.bpm_duration.set("50")
            state.bpm_parallel.set(True)
            state.bpm_workers.set("2")
        finally:
            frame.destroy()

        assert bpm_config.load_recursive() is True
        assert bpm_config.load_bpm_min() == "60"
        assert bpm_config.load_bpm_max() == "200"
        assert bpm_config.load_duration() == "50"
        assert bpm_config.load_parallel() is True
        assert bpm_config.load_workers() == "2"

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        from bpm_analyzer.core import parameters

        state.bpm_recursive.set(True)
        state.bpm_range_min.set("60")
        state.bpm_range_max.set("200")
        state.bpm_duration.set("50")
        state.bpm_parallel.set(True)
        state.bpm_workers.set("2")

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "bpm_recursive": True,
                        "bpm_range_min": "60",
                        "bpm_range_max": "200",
                        "bpm_duration": "50",
                        "bpm_parallel": True,
                        "bpm_workers": "2",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.bpm_recursive.get() is True
        assert fresh.bpm_range_min.get() == "60"
        assert fresh.bpm_range_max.get() == "200"
        assert fresh.bpm_duration.get() == "50"
        assert fresh.bpm_parallel.get() is True
        assert fresh.bpm_workers.get() == "2"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["bpm_recursive"] is True
        assert data["bpm_min"] == "60"
        assert data["bpm_max"] == "200"
        assert data["bpm_duration"] == "50"
        assert data["bpm_parallel_mode"] is True
        assert data["bpm_max_workers"] == "2"
        for key in (
            "bpm_recursive",
            "bpm_range_min",
            "bpm_range_max",
            "bpm_duration",
            "bpm_parallel",
            "bpm_workers",
        ):
            assert key not in data["card_settings"]


class TestKeySharedPreferences:
    """Changed in 4.1.0: W3-6 gives Key Detector one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from key_detector.utils import config as key_config

        suite_config._invalidate_cache()
        key_config.save_recursive(True)
        key_config.save_duration("120")
        key_config.save_parallel(True)
        key_config.save_workers("2")

        fresh = AppState()

        assert fresh.key_recursive.get() is True
        assert fresh.key_duration.get() == "120"
        assert fresh.key_parallel.get() is True
        assert fresh.key_workers.get() == "2"

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from key_detector.utils import config as key_config
        from master_driver.ui.cards import key_card

        frame = tk.Frame(root)
        try:
            key_card.build(frame, state)
            state.key_recursive.set(True)
            state.key_duration.set("120")
            state.key_parallel.set(True)
            state.key_workers.set("2")
        finally:
            frame.destroy()

        assert key_config.load_recursive() is True
        assert key_config.load_duration() == "120"
        assert key_config.load_parallel() is True
        assert key_config.load_workers() == "2"

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        from key_detector.core import parameters

        state.key_recursive.set(True)
        state.key_duration.set("120")
        state.key_parallel.set(True)
        state.key_workers.set("2")

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "key_recursive": True,
                        "key_duration": "120",
                        "key_parallel": True,
                        "key_workers": "2",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.key_recursive.get() is True
        assert fresh.key_duration.get() == "120"
        assert fresh.key_parallel.get() is True
        assert fresh.key_workers.get() == "2"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["key_recursive"] is True
        assert data["key_duration"] == "120"
        assert data["key_parallel_mode"] is True
        assert data["key_max_workers"] == "2"
        for key in (
            "key_recursive",
            "key_duration",
            "key_parallel",
            "key_workers",
        ):
            assert key not in data["card_settings"]


class TestMoodSharedPreferences:
    """Changed in 4.1.0: W3-7 gives Mood Analyzer one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from mood_analyzer.utils import config as mood_config

        suite_config._invalidate_cache()
        mood_config.save_recursive(True)
        mood_config.save_duration("120")
        mood_config.save_parallel(True)
        mood_config.save_workers("2")

        fresh = AppState()

        assert fresh.mood_recursive.get() is True
        assert fresh.mood_duration.get() == "120"
        assert fresh.mood_parallel.get() is True
        assert fresh.mood_workers.get() == "2"

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from master_driver.ui.cards import mood_analyzer_card
        from mood_analyzer.utils import config as mood_config

        frame = tk.Frame(root)
        try:
            mood_analyzer_card.build(frame, state)
            state.mood_recursive.set(True)
            state.mood_duration.set("120")
            state.mood_parallel.set(True)
            state.mood_workers.set("2")
        finally:
            frame.destroy()

        assert mood_config.load_recursive() is True
        assert mood_config.load_duration() == "120"
        assert mood_config.load_parallel() is True
        assert mood_config.load_workers() == "2"

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        from mood_analyzer.core import parameters

        state.mood_recursive.set(True)
        state.mood_duration.set("120")
        state.mood_parallel.set(True)
        state.mood_workers.set("2")

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "mood_recursive": True,
                        "mood_duration": "120",
                        "mood_parallel": True,
                        "mood_workers": "2",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.mood_recursive.get() is True
        assert fresh.mood_duration.get() == "120"
        assert fresh.mood_parallel.get() is True
        assert fresh.mood_workers.get() == "2"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["mood_recursive"] is True
        assert data["mood_duration"] == "120"
        assert data["mood_parallel_mode"] is True
        assert data["mood_max_workers"] == "2"
        for key in (
            "mood_recursive",
            "mood_duration",
            "mood_parallel",
            "mood_workers",
        ):
            assert key not in data["card_settings"]


class TestLyricsSharedPreferences:
    """Changed in 4.1.0: W3-8 gives Lyrics Manager one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from lyrics_manager.utils import config as lyrics_config

        suite_config._invalidate_cache()
        lyrics_config.save_provider("sidecar")
        lyrics_config.save_request_timeout("15")
        lyrics_config.save_skip_existing(False)
        lyrics_config.save_plain_fallback(False)
        lyrics_config.save_recursive(True)
        lyrics_config.save_parallel(True)
        lyrics_config.save_workers("2")

        fresh = AppState()

        assert fresh.lyrics_provider.get() == "sidecar"
        assert fresh.lyrics_request_timeout.get() == "15"
        assert fresh.lyrics_skip_existing.get() is False
        assert fresh.lyrics_plain_fallback.get() is False
        assert fresh.lyrics_recursive.get() is True
        assert fresh.lyrics_parallel.get() is True
        assert fresh.lyrics_workers.get() == "2"

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from lyrics_manager.utils import config as lyrics_config
        from master_driver.ui.cards import lyrics_manager_card

        frame = tk.Frame(root)
        try:
            lyrics_manager_card.build(frame, state)
            state.lyrics_provider.set("sidecar")
            state.lyrics_request_timeout.set("15")
            state.lyrics_skip_existing.set(False)
            state.lyrics_plain_fallback.set(False)
            state.lyrics_recursive.set(True)
            state.lyrics_parallel.set(True)
            state.lyrics_workers.set("2")
        finally:
            frame.destroy()

        assert lyrics_config.load_provider() == "sidecar"
        assert lyrics_config.load_request_timeout() == "15"
        assert lyrics_config.load_skip_existing() is False
        assert lyrics_config.load_plain_fallback() is False
        assert lyrics_config.load_recursive() is True
        assert lyrics_config.load_parallel() is True
        assert lyrics_config.load_workers() == "2"

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        from lyrics_manager.core import parameters

        state.lyrics_provider.set("sidecar")
        state.lyrics_request_timeout.set("15")
        state.lyrics_skip_existing.set(False)
        state.lyrics_plain_fallback.set(False)
        state.lyrics_recursive.set(True)
        state.lyrics_parallel.set(True)
        state.lyrics_workers.set("2")

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "lyrics_provider": "sidecar",
                        "lyrics_request_timeout": "15",
                        "lyrics_skip_existing": False,
                        "lyrics_plain_fallback": False,
                        "lyrics_recursive": True,
                        "lyrics_parallel": True,
                        "lyrics_workers": "2",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.lyrics_provider.get() == "sidecar"
        assert fresh.lyrics_request_timeout.get() == "15"
        assert fresh.lyrics_skip_existing.get() is False
        assert fresh.lyrics_plain_fallback.get() is False
        assert fresh.lyrics_recursive.get() is True
        assert fresh.lyrics_parallel.get() is True
        assert fresh.lyrics_workers.get() == "2"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["lyrics_provider"] == "sidecar"
        assert data["lyrics_request_timeout"] == "15"
        assert data["lyrics_skip_existing"] is False
        assert data["lyrics_plain_fallback"] is False
        assert data["lyrics_recursive"] is True
        assert data["lyrics_parallel_mode"] is True
        assert data["lyrics_max_workers"] == "2"
        for key in (
            "lyrics_provider",
            "lyrics_request_timeout",
            "lyrics_skip_existing",
            "lyrics_plain_fallback",
            "lyrics_recursive",
            "lyrics_parallel",
            "lyrics_workers",
        ):
            assert key not in data["card_settings"]


class TestTempoSharedPreferences:
    """Changed in 4.1.0: W3-9 gives Tempo Analyzer one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from tempo_analyzer.utils import config as tempo_config

        suite_config._invalidate_cache()
        tempo_config.save_scheme("English")
        tempo_config.save_recursive(True)

        fresh = AppState()

        assert fresh.tempo_scheme.get() == "English"
        assert fresh.tempo_recursive.get() is True

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from master_driver.ui.cards import tempo_card
        from tempo_analyzer.utils import config as tempo_config

        frame = tk.Frame(root)
        try:
            tempo_card.build(frame, state)
            state.tempo_scheme.set("English")
            state.tempo_recursive.set(True)
        finally:
            frame.destroy()

        assert tempo_config.load_scheme() == "English"
        assert tempo_config.load_recursive() is True

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        from tempo_analyzer.core import parameters

        state.tempo_scheme.set("English")
        state.tempo_recursive.set(True)

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "tempo_scheme": "English",
                        "tempo_recursive": True,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.tempo_scheme.get() == "English"
        assert fresh.tempo_recursive.get() is True

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["tempo_scheme"] == "English"
        assert data["tempo_recursive"] is True
        for key in ("tempo_scheme", "tempo_recursive"):
            assert key not in data["card_settings"]


class TestRestorationSharedPreferences:
    """Changed in 4.1.0: W4-1 gives Restoration one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from restoration.utils import config as restoration_config

        suite_config._invalidate_cache()
        restoration_config.save_recursive(True)
        restoration_config.save_stages("decrackle,declip")
        restoration_config.save_mode("decrackle")
        restoration_config.save_threshold(0.75)
        restoration_config.save_max_run(12)
        restoration_config.save_crackle_ratio(5.5)
        restoration_config.save_crackle_max_ms(3.5)
        restoration_config.save_wow_drift(4.5)
        restoration_config.save_dereverb_rt60(0.9)

        fresh = AppState()

        assert fresh.restoration_recursive.get() is True
        assert fresh.restore_stages.get() == "decrackle,declip"
        assert fresh.restore_mode.get() == "decrackle"
        assert fresh.restore_threshold.get() == "0.75"
        assert fresh.restore_max_run.get() == "12"
        assert fresh.restore_crackle_ratio.get() == "5.5"
        assert fresh.restore_crackle_max_ms.get() == "3.5"
        assert fresh.restore_wow_drift.get() == "4.5"
        assert fresh.restore_dereverb_rt60.get() == "0.9"

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from master_driver.ui.cards import restoration_card
        from restoration.utils import config as restoration_config

        frame = tk.Frame(root)
        try:
            restoration_card.build(frame, state)
            state.restoration_recursive.set(True)
            state.restore_stages.set("decrackle,declip")
            state.restore_mode.set("decrackle")
            state.restore_threshold.set("0.75")
            state.restore_max_run.set("12")
            state.restore_crackle_ratio.set("5.5")
            state.restore_crackle_max_ms.set("3.5")
            state.restore_wow_drift.set("4.5")
            state.restore_dereverb_rt60.set("0.9")
        finally:
            frame.destroy()

        assert restoration_config.load_recursive() is True
        assert restoration_config.load_stages() == "decrackle,declip"
        assert restoration_config.load_mode() == "decrackle"
        assert restoration_config.load_threshold() == "0.75"
        assert restoration_config.load_max_run() == "12"
        assert restoration_config.load_crackle_ratio() == "5.5"
        assert restoration_config.load_crackle_max_ms() == "3.5"
        assert restoration_config.load_wow_drift() == "4.5"
        assert restoration_config.load_dereverb_rt60() == "0.9"

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        from restoration.core import parameters

        state.restoration_recursive.set(True)
        state.restore_stages.set("decrackle,declip")
        state.restore_mode.set("decrackle")
        state.restore_threshold.set("0.75")
        state.restore_max_run.set("12")
        state.restore_crackle_ratio.set("5.5")
        state.restore_crackle_max_ms.set("3.5")
        state.restore_wow_drift.set("4.5")
        state.restore_dereverb_rt60.set("0.9")

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "restoration_recursive": True,
                        "restore_stages": "decrackle,declip",
                        "restore_mode": "decrackle",
                        "restore_threshold": "0.75",
                        "restore_max_run": "12",
                        "restore_crackle_ratio": "5.5",
                        "restore_crackle_max_ms": "3.5",
                        "restore_wow_drift": "4.5",
                        "restore_dereverb_rt60": "0.9",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.restoration_recursive.get() is True
        assert fresh.restore_stages.get() == "decrackle,declip"
        assert fresh.restore_mode.get() == "decrackle"
        assert fresh.restore_threshold.get() == "0.75"
        assert fresh.restore_max_run.get() == "12"
        assert fresh.restore_crackle_ratio.get() == "5.5"
        assert fresh.restore_crackle_max_ms.get() == "3.5"
        assert fresh.restore_wow_drift.get() == "4.5"
        assert fresh.restore_dereverb_rt60.get() == "0.9"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["restoration_recursive"] is True
        assert data["restore_stages"] == "decrackle,declip"
        assert data["restore_mode"] == "decrackle"
        assert data["restore_threshold"] == "0.75"
        assert data["restore_max_run"] == "12"
        assert data["restore_crackle_ratio"] == "5.5"
        assert data["restore_crackle_max_ms"] == "3.5"
        assert data["restore_wow_drift"] == "4.5"
        assert data["restore_dereverb_rt60"] == "0.9"
        for key in (
            "restoration_recursive",
            "restore_stages",
            "restore_mode",
            "restore_threshold",
            "restore_max_run",
            "restore_crackle_ratio",
            "restore_crackle_max_ms",
            "restore_wow_drift",
            "restore_dereverb_rt60",
        ):
            assert key not in data["card_settings"]


class TestSpectralRepairSharedPreferences:
    """Changed in 4.1.0: W4-2 gives Spectral Repair one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(
        self, state, cfg_path, root
    ) -> None:
        from spectral_repair.utils import config as prefs

        suite_config._invalidate_cache()
        prefs.save_operation("heal")
        prefs.save_band("400-480")
        prefs.save_start("0.2")
        prefs.save_end("0.8")
        prefs.save_attenuation(-18)
        prefs.save_method("harmonic")
        prefs.save_n_fft(4096)

        fresh = AppState()

        assert fresh.spectral_repair_op.get() == "heal"
        assert fresh.spectral_repair_band.get() == "400-480"
        assert fresh.spectral_repair_start.get() == "0.2"
        assert fresh.spectral_repair_end.get() == "0.8"
        assert fresh.spectral_repair_db.get() == "-18"
        assert fresh.spectral_repair_method.get() == "harmonic"
        assert fresh.spectral_repair_n_fft.get() == "4096"

    def test_a_card_change_saves_for_a_fresh_window(
        self, state, cfg_path, root
    ) -> None:
        import tkinter as tk

        from master_driver.ui.cards import spectral_repair_card
        from spectral_repair.utils import config as prefs

        frame = tk.Frame(root)
        try:
            spectral_repair_card.build(frame, state)
            state.spectral_repair_op.set("heal")
            state.spectral_repair_band.set("400-480")
            state.spectral_repair_start.set("0.2")
            state.spectral_repair_end.set("0.8")
            state.spectral_repair_db.set("-18")
            state.spectral_repair_method.set("harmonic")
            state.spectral_repair_n_fft.set("4096")
        finally:
            frame.destroy()

        assert prefs.load_operation() == "heal"
        assert prefs.load_band() == "400-480"
        assert prefs.load_start() == "0.2"
        assert prefs.load_end() == "0.8"
        assert prefs.load_attenuation() == "-18"
        assert prefs.load_method() == "harmonic"
        assert prefs.load_n_fft() == "4096"

    def test_card_settings_do_not_store_the_shared_keys(self, state, cfg_path) -> None:
        from spectral_repair.core import parameters

        state.spectral_repair_op.set("heal")
        state.spectral_repair_db.set("-18")

        suite_config.save_card_settings(state)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, state, cfg_path) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "spectral_repair_op": "heal",
                        "spectral_repair_band": "400-480",
                        "spectral_repair_start": "0.2",
                        "spectral_repair_end": "0.8",
                        "spectral_repair_db": "-18",
                        "spectral_repair_method": "harmonic",
                        "spectral_repair_n_fft": "4096",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState()

        assert fresh.spectral_repair_op.get() == "heal"
        assert fresh.spectral_repair_band.get() == "400-480"
        assert fresh.spectral_repair_start.get() == "0.2"
        assert fresh.spectral_repair_end.get() == "0.8"
        assert fresh.spectral_repair_db.get() == "-18"
        assert fresh.spectral_repair_method.get() == "harmonic"
        assert fresh.spectral_repair_n_fft.get() == "4096"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["spectral_repair_op"] == "heal"
        assert data["spectral_repair_band"] == "400-480"
        assert data["spectral_repair_start"] == "0.2"
        assert data["spectral_repair_end"] == "0.8"
        assert data["spectral_repair_db"] == "-18"
        assert data["spectral_repair_method"] == "harmonic"
        assert data["spectral_repair_n_fft"] == "4096"
        for key in (
            "spectral_repair_op",
            "spectral_repair_band",
            "spectral_repair_start",
            "spectral_repair_end",
            "spectral_repair_db",
            "spectral_repair_method",
            "spectral_repair_n_fft",
        ):
            assert key not in data["card_settings"]


class TestTagFieldUpdaterSharedPreferences:
    """Changed in 4.1.0: W4-3 gives Tag Field Updater one saved store (D3)."""

    def test_saved_values_seed_a_fresh_card_state(self, cfg_path, root) -> None:
        from tag_field_updater.utils import config as prefs

        prefs.save_selected_template("GenreClean")
        prefs.save_selected_group("Bandcamp")
        prefs.save_filename_mode(True)
        prefs.save_patterns("%artist% - %title%\n%track% %title%")
        prefs.save_only_fill_blanks(False)

        fresh = AppState(master=root)

        assert fresh.tag_field_updater_rule_template.get() == "GenreClean"
        assert fresh.tag_field_updater_action_group.get() == "Bandcamp"
        assert fresh.tag_field_updater_filename_mode.get() is True
        assert (
            fresh.tag_field_updater_patterns.get()
            == "%artist% - %title%\n%track% %title%"
        )
        assert fresh.tag_field_updater_only_fill_blanks.get() is False

    def test_a_card_change_saves_for_a_fresh_window(self, cfg_path, root) -> None:
        import tkinter as tk

        from master_driver.ui.cards import tag_field_updater_card
        from tag_field_updater.utils import config as prefs

        fresh = AppState(master=root)
        frame = tk.Frame(root)
        try:
            tag_field_updater_card.build(frame, fresh)
            fresh.tag_field_updater_rule_template.set("")
            fresh.tag_field_updater_action_group.set("Bandcamp")
            fresh.tag_field_updater_filename_mode.set(True)
            fresh.tag_field_updater_patterns.set("%track% %title%")
            fresh.tag_field_updater_only_fill_blanks.set(False)
        finally:
            frame.destroy()

        assert prefs.load_selected_template() == ""
        assert prefs.load_selected_group() == "Bandcamp"
        assert prefs.load_filename_mode() is True
        assert prefs.load_patterns() == "%track% %title%"
        assert prefs.load_only_fill_blanks() is False

    def test_card_settings_do_not_store_the_shared_keys(self, cfg_path, root) -> None:
        from tag_field_updater.core import parameters

        fresh = AppState(master=root)
        fresh.tag_field_updater_action_group.set("Bandcamp")
        fresh.tag_field_updater_only_fill_blanks.set(False)

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, cfg_path, root) -> None:
        from tag_field_updater.core.filename_patterns import DEFAULT_PATTERNS

        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "tag_field_updater_rule_template": "OldTpl",
                        "tag_field_updater_action_group": "OldGroup",
                        "tag_field_updater_filename_mode": True,
                        "tag_field_updater_patterns": "%artist% - %title%",
                        "tag_field_updater_only_fill_blanks": False,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState(master=root)

        assert fresh.tag_field_updater_rule_template.get() == "OldTpl"
        assert fresh.tag_field_updater_action_group.get() == "OldGroup"
        assert fresh.tag_field_updater_filename_mode.get() is True
        assert fresh.tag_field_updater_patterns.get() == "%artist% - %title%"
        assert fresh.tag_field_updater_only_fill_blanks.get() is False
        assert fresh.tag_field_updater_patterns.get() != "\n".join(DEFAULT_PATTERNS)

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["tag_field_updater_rule_template"] == "OldTpl"
        assert data["tag_field_updater_action_group"] == "OldGroup"
        assert data["tag_field_updater_filename_mode"] is True
        assert data["tag_field_updater_patterns"] == "%artist% - %title%"
        assert data["tag_field_updater_only_fill_blanks"] is False
        for key in (
            "tag_field_updater_rule_template",
            "tag_field_updater_action_group",
            "tag_field_updater_filename_mode",
            "tag_field_updater_patterns",
            "tag_field_updater_only_fill_blanks",
        ):
            assert key not in data["card_settings"]

    def test_the_five_state_variables_are_declared_external(self) -> None:
        from tag_field_updater.core import parameters

        assert set(parameters.EXTERNAL_CARD_SETTINGS) <= set(
            AppState.external_card_setting_names
        )
        for name in parameters.EXTERNAL_CARD_SETTINGS:
            assert AppState.external_card_setting_aliases[name] == name


class TestAudioJoinerSharedPreferences:
    """Changed in 4.1.0: W4-4 gives Audio Joiner one saved store (D3)."""

    def test_saved_values_seed_a_fresh_card_state(self, cfg_path, root) -> None:
        from audio_joiner.utils import config as prefs

        prefs.save_order("b.wav,a.wav")
        prefs.save_output("out.wav")
        prefs.save_gap_ms("300")
        prefs.save_crossfade_ms("0")
        prefs.save_copy(False)

        fresh = AppState(master=root)

        assert fresh.audio_joiner_order.get() == "b.wav,a.wav"
        assert fresh.audio_joiner_output.get() == "out.wav"
        assert fresh.audio_joiner_gap_ms.get() == "300"
        assert fresh.audio_joiner_crossfade_ms.get() == "0"
        assert fresh.audio_joiner_copy.get() is False

    def test_a_card_change_saves_for_a_fresh_window(self, cfg_path, root) -> None:
        import tkinter as tk

        from audio_joiner.utils import config as prefs
        from master_driver.ui.cards import audio_joiner_card

        fresh = AppState(master=root)
        frame = tk.Frame(root)
        try:
            audio_joiner_card.build(frame, fresh)
            fresh.audio_joiner_order.set("b.wav,a.wav")
            fresh.audio_joiner_output.set("out.wav")
            fresh.audio_joiner_gap_ms.set("400")
            fresh.audio_joiner_crossfade_ms.set("0")
            fresh.audio_joiner_copy.set(False)
        finally:
            frame.destroy()

        assert prefs.load_order() == "b.wav,a.wav"
        assert prefs.load_output() == "out.wav"
        assert prefs.load_gap_ms() == "400"
        assert prefs.load_crossfade_ms() == "0"
        assert prefs.load_copy() is False

    def test_card_settings_do_not_store_the_shared_keys(self, cfg_path, root) -> None:
        from audio_joiner.core import parameters

        fresh = AppState(master=root)
        fresh.audio_joiner_order.set("b.wav")
        fresh.audio_joiner_gap_ms.set("300")

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, cfg_path, root) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "audio_joiner_order": "OldOrder",
                        "audio_joiner_output": "old.wav",
                        "audio_joiner_gap_ms": "400",
                        "audio_joiner_crossfade_ms": "0",
                        "audio_joiner_copy": False,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState(master=root)

        assert fresh.audio_joiner_order.get() == "OldOrder"
        assert fresh.audio_joiner_output.get() == "old.wav"
        assert fresh.audio_joiner_gap_ms.get() == "400"
        assert fresh.audio_joiner_crossfade_ms.get() == "0"
        assert fresh.audio_joiner_copy.get() is False

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["audio_joiner_order"] == "OldOrder"
        assert data["audio_joiner_output"] == "old.wav"
        assert data["audio_joiner_gap_ms"] == "400"
        assert data["audio_joiner_crossfade_ms"] == "0"
        assert data["audio_joiner_copy"] is False
        for key in (
            "audio_joiner_order",
            "audio_joiner_output",
            "audio_joiner_gap_ms",
            "audio_joiner_crossfade_ms",
            "audio_joiner_copy",
        ):
            assert key not in data["card_settings"]

    def test_the_five_state_variables_are_declared_external(self) -> None:
        from audio_joiner.core import parameters

        assert set(parameters.EXTERNAL_CARD_SETTINGS) <= set(
            AppState.external_card_setting_names
        )
        for name in parameters.EXTERNAL_CARD_SETTINGS:
            assert AppState.external_card_setting_aliases[name] == name


class TestStemSeparatorSharedPreferences:
    """Changed in 4.1.0: W4-5 gives Stem Separator one saved store (D3)."""

    @staticmethod
    def _save_all(tmp_path) -> None:
        from stem_separator.utils import config as prefs

        prefs.save_recursive(True)
        prefs.save_output_dir(str(tmp_path / "saved_stems"))
        prefs.save_format("flac")
        prefs.save_bit_depth("24")
        prefs.save_sample_rate("source")
        prefs.save_model("htdemucs_6s")
        prefs.save_device("cpu")
        prefs.save_two_stem(True)
        prefs.save_vocals(False)
        prefs.save_drums(True)
        prefs.save_bass(False)
        prefs.save_other(True)
        prefs.save_guitar(False)
        prefs.save_piano(True)
        prefs.save_mix(True)

    def test_saved_values_seed_a_fresh_card_state(
        self, cfg_path, root, tmp_path
    ) -> None:
        self._save_all(tmp_path)

        fresh = AppState(master=root)

        assert fresh.stem_recursive.get() is True
        assert fresh.stem_separator_output_dir.get() == str(tmp_path / "saved_stems")
        assert fresh.stem_separator_format.get() == "flac"
        assert fresh.stem_separator_bit_depth.get() == "24"
        assert fresh.stem_separator_sample_rate.get() == "source"
        assert fresh.stem_separator_model.get() == "htdemucs_6s"
        assert fresh.stem_separator_device.get() == "cpu"
        assert fresh.stem_separator_two_stem.get() is True
        assert fresh.stem_separator_vocals.get() is False
        assert fresh.stem_separator_drums.get() is True
        assert fresh.stem_separator_bass.get() is False
        assert fresh.stem_separator_other.get() is True
        assert fresh.stem_separator_guitar.get() is False
        assert fresh.stem_separator_piano.get() is True
        assert fresh.stem_separator_mix.get() is True

    def test_a_card_change_saves_for_a_fresh_window(self, cfg_path, root) -> None:
        import tkinter as tk

        from master_driver.ui.cards import stem_separator_card
        from stem_separator.utils import config as prefs

        fresh = AppState(master=root)
        frame = tk.Frame(root)
        try:
            stem_separator_card.build(frame, fresh)
            fresh.stem_recursive.set(True)
            fresh.stem_separator_output_dir.set("D:/card-stems")
            fresh.stem_separator_format.set("flac")
            fresh.stem_separator_bit_depth.set("24")
            fresh.stem_separator_sample_rate.set("source")
            fresh.stem_separator_model.set("htdemucs_6s")
            fresh.stem_separator_device.set("cpu")
            fresh.stem_separator_two_stem.set(True)
            fresh.stem_separator_vocals.set(False)
            fresh.stem_separator_drums.set(False)
            fresh.stem_separator_bass.set(True)
            fresh.stem_separator_other.set(False)
            fresh.stem_separator_guitar.set(True)
            fresh.stem_separator_piano.set(False)
            fresh.stem_separator_mix.set(True)
        finally:
            frame.destroy()

        assert prefs.load_recursive() is True
        assert prefs.load_output_dir() == "D:/card-stems"
        assert prefs.load_format() == "flac"
        assert prefs.load_bit_depth() == "24"
        assert prefs.load_sample_rate() == "source"
        assert prefs.load_model() == "htdemucs_6s"
        assert prefs.load_device() == "cpu"
        assert prefs.load_two_stem() is True
        assert prefs.load_vocals() is False
        assert prefs.load_drums() is False
        assert prefs.load_bass() is True
        assert prefs.load_other() is False
        assert prefs.load_guitar() is True
        assert prefs.load_piano() is False
        assert prefs.load_mix() is True

    def test_card_settings_do_not_store_the_shared_keys(self, cfg_path, root) -> None:
        from stem_separator.core import parameters

        fresh = AppState(master=root)
        fresh.stem_separator_output_dir.set("D:/card-stems")
        fresh.stem_separator_model.set("htdemucs_6s")

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.STATE_VARIABLES.values():
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(
        self, cfg_path, root, tmp_path
    ) -> None:
        legacy = {
            "stem_recursive": True,
            "stem_separator_output_dir": str(tmp_path / "old_stems"),
            "stem_separator_format": "flac",
            "stem_separator_bit_depth": "24",
            "stem_separator_sample_rate": "source",
            "stem_separator_model": "htdemucs_6s",
            "stem_separator_device": "cpu",
            "stem_separator_two_stem": True,
            "stem_separator_vocals": False,
            "stem_separator_drums": True,
            "stem_separator_bass": False,
            "stem_separator_other": True,
            "stem_separator_guitar": False,
            "stem_separator_piano": True,
            "stem_separator_mix": True,
        }
        cfg_path.write_text(json.dumps({"card_settings": legacy}), encoding="utf-8")
        suite_config._invalidate_cache()

        fresh = AppState(master=root)

        assert fresh.stem_recursive.get() is True
        assert fresh.stem_separator_output_dir.get() == str(tmp_path / "old_stems")
        assert fresh.stem_separator_format.get() == "flac"
        assert fresh.stem_separator_bit_depth.get() == "24"
        assert fresh.stem_separator_sample_rate.get() == "source"
        assert fresh.stem_separator_model.get() == "htdemucs_6s"
        assert fresh.stem_separator_device.get() == "cpu"
        assert fresh.stem_separator_two_stem.get() is True
        assert fresh.stem_separator_vocals.get() is False
        assert fresh.stem_separator_piano.get() is True
        assert fresh.stem_separator_mix.get() is True

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        for key in legacy:
            assert data[key] == legacy[key]
            assert key not in data["card_settings"]

    def test_the_fifteen_state_variables_are_declared_external(self) -> None:
        from stem_separator.core import parameters

        assert set(parameters.EXTERNAL_CARD_SETTINGS) <= set(
            AppState.external_card_setting_names
        )
        for name in parameters.EXTERNAL_CARD_SETTINGS:
            assert AppState.external_card_setting_aliases[name] == name


class TestWaveformEditorSharedPreferences:
    """Changed in 4.1.0: W4-6 gives Waveform Editor one saved store (D3)."""

    def test_saved_values_seed_a_fresh_card_state(self, cfg_path, root) -> None:
        from waveform_editor.utils import config as prefs

        prefs.save_edits("crop:0-1")
        prefs.save_in_place(False)
        prefs.save_output_dir("D:/saved-edits")
        prefs.save_format("flac")

        fresh = AppState(master=root)

        assert fresh.waveform_edits.get() == "crop:0-1"
        assert fresh.waveform_in_place.get() is False
        assert fresh.waveform_output_dir.get() == "D:/saved-edits"
        assert fresh.waveform_format.get() == "flac"

    def test_a_card_change_saves_for_a_fresh_window(self, cfg_path, root) -> None:
        import tkinter as tk

        from master_driver.ui.cards import waveform_editor_card
        from waveform_editor.utils import config as prefs

        fresh = AppState(master=root)
        frame = tk.Frame(root)
        try:
            waveform_editor_card.build(frame, fresh)
            fresh.waveform_edits.set("gain:-3")
            fresh.waveform_in_place.set(False)
            fresh.waveform_output_dir.set("D:/card-edits")
            fresh.waveform_format.set("flac")
        finally:
            frame.destroy()

        assert prefs.load_edits() == "gain:-3"
        assert prefs.load_in_place() is False
        assert prefs.load_output_dir() == "D:/card-edits"
        assert prefs.load_format() == "flac"

    def test_card_settings_do_not_store_the_shared_keys(self, cfg_path, root) -> None:
        from waveform_editor.core import parameters

        fresh = AppState(master=root)
        fresh.waveform_edits.set("gain:-3")
        fresh.waveform_output_dir.set("D:/card-edits")

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, cfg_path, root) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "waveform_edits": "OldEdit",
                        "waveform_in_place": False,
                        "waveform_output_dir": "D:/old-edits",
                        "waveform_format": "flac",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState(master=root)

        assert fresh.waveform_edits.get() == "OldEdit"
        assert fresh.waveform_in_place.get() is False
        assert fresh.waveform_output_dir.get() == "D:/old-edits"
        assert fresh.waveform_format.get() == "flac"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["waveform_edits"] == "OldEdit"
        assert data["waveform_in_place"] is False
        assert data["waveform_output_dir"] == "D:/old-edits"
        assert data["waveform_format"] == "flac"
        for key in (
            "waveform_edits",
            "waveform_in_place",
            "waveform_output_dir",
            "waveform_format",
        ):
            assert key not in data["card_settings"]

    def test_the_four_state_variables_are_declared_external(self) -> None:
        from waveform_editor.core import parameters

        assert set(parameters.EXTERNAL_CARD_SETTINGS) <= set(
            AppState.external_card_setting_names
        )
        for name in parameters.EXTERNAL_CARD_SETTINGS:
            assert AppState.external_card_setting_aliases[name] == name


class TestSpectralViewerSharedPreferences:
    """Changed in 4.1.0: W4-7 gives Spectral Viewer one saved store (D3)."""

    def test_saved_values_seed_a_fresh_card_state(self, cfg_path, root) -> None:
        from spectral_viewer.utils import config as prefs

        prefs.save_output_dir("D:/spectrograms")
        prefs.save_start_s("0.5")
        prefs.save_end_s("2.5")
        prefs.save_max_freq("4000")
        prefs.save_db_range("60")
        prefs.save_n_fft("4096")
        prefs.save_cmap("viridis")

        fresh = AppState(master=root)

        assert fresh.spectral_output_dir.get() == "D:/spectrograms"
        assert fresh.spectral_start_s.get() == "0.5"
        assert fresh.spectral_end_s.get() == "2.5"
        assert fresh.spectral_max_freq.get() == "4000"
        assert fresh.spectral_db_range.get() == "60"
        assert fresh.spectral_n_fft.get() == "4096"
        assert fresh.spectral_cmap.get() == "viridis"

    def test_a_card_change_saves_for_a_fresh_window(self, cfg_path, root) -> None:
        import tkinter as tk

        from master_driver.ui.cards import spectral_viewer_card
        from spectral_viewer.utils import config as prefs

        fresh = AppState(master=root)
        frame = tk.Frame(root)
        try:
            spectral_viewer_card.build(frame, fresh)
            fresh.spectral_output_dir.set("D:/card-exports")
            fresh.spectral_start_s.set("1.5")
            fresh.spectral_end_s.set("3.5")
            fresh.spectral_max_freq.set("8000")
            fresh.spectral_db_range.set("70")
            fresh.spectral_n_fft.set("1024")
            fresh.spectral_cmap.set("gray")
        finally:
            frame.destroy()

        assert prefs.load_output_dir() == "D:/card-exports"
        assert prefs.load_start_s() == "1.5"
        assert prefs.load_end_s() == "3.5"
        assert prefs.load_max_freq() == "8000"
        assert prefs.load_db_range() == "70"
        assert prefs.load_n_fft() == "1024"
        assert prefs.load_cmap() == "gray"

    def test_card_settings_do_not_store_the_shared_keys(self, cfg_path, root) -> None:
        from spectral_viewer.core import parameters

        fresh = AppState(master=root)
        fresh.spectral_output_dir.set("D:/card-exports")
        fresh.spectral_cmap.set("gray")

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, cfg_path, root) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "spectral_output_dir": "D:/old-spectrograms",
                        "spectral_start_s": "0.5",
                        "spectral_end_s": "2.5",
                        "spectral_max_freq": "4000",
                        "spectral_db_range": "60",
                        "spectral_n_fft": "4096",
                        "spectral_cmap": "viridis",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState(master=root)

        assert fresh.spectral_output_dir.get() == "D:/old-spectrograms"
        assert fresh.spectral_start_s.get() == "0.5"
        assert fresh.spectral_end_s.get() == "2.5"
        assert fresh.spectral_max_freq.get() == "4000"
        assert fresh.spectral_db_range.get() == "60"
        assert fresh.spectral_n_fft.get() == "4096"
        assert fresh.spectral_cmap.get() == "viridis"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["spectral_output_dir"] == "D:/old-spectrograms"
        assert data["spectral_start_s"] == "0.5"
        assert data["spectral_end_s"] == "2.5"
        assert data["spectral_max_freq"] == "4000"
        assert data["spectral_db_range"] == "60"
        assert data["spectral_n_fft"] == "4096"
        assert data["spectral_cmap"] == "viridis"
        for key in (
            "spectral_output_dir",
            "spectral_start_s",
            "spectral_end_s",
            "spectral_max_freq",
            "spectral_db_range",
            "spectral_n_fft",
            "spectral_cmap",
        ):
            assert key not in data["card_settings"]

    def test_the_seven_state_variables_are_declared_external(self) -> None:
        from spectral_viewer.core import parameters

        assert set(parameters.EXTERNAL_CARD_SETTINGS) <= set(
            AppState.external_card_setting_names
        )
        for name in parameters.EXTERNAL_CARD_SETTINGS:
            assert AppState.external_card_setting_aliases[name] == name


class TestDuplicateFinderSharedPreferences:
    """Changed in 4.1.0: W4-8 gives Duplicate Finder one saved store (D3)."""

    def test_saved_values_seed_a_fresh_card_state(self, cfg_path, root) -> None:
        from duplicate_finder.utils import config as prefs

        prefs.save_exact_mode("only")
        prefs.save_threshold("0.25")
        prefs.save_disposition("delete")
        prefs.save_quarantine_dir("D:/quarantine")

        fresh = AppState(master=root)

        assert fresh.duplicate_exact_mode.get() == "only"
        assert fresh.duplicate_threshold.get() == "0.25"
        assert fresh.duplicate_disposition.get() == "delete"
        assert fresh.duplicate_quarantine_dir.get() == "D:/quarantine"

    def test_a_card_change_saves_for_a_fresh_window(self, cfg_path, root) -> None:
        import tkinter as tk

        from duplicate_finder.utils import config as prefs
        from master_driver.ui.cards import duplicate_finder_card

        fresh = AppState(master=root)
        frame = tk.Frame(root)
        try:
            duplicate_finder_card.build(frame, fresh)
            fresh.duplicate_exact_mode.set("also")
            fresh.duplicate_threshold.set("0.3")
            fresh.duplicate_disposition.set("asx-stub")
            fresh.duplicate_quarantine_dir.set("D:/card-quarantine")
        finally:
            frame.destroy()

        assert prefs.load_exact_mode() == "also"
        assert prefs.load_threshold() == "0.3"
        assert prefs.load_disposition() == "asx-stub"
        assert prefs.load_quarantine_dir() == "D:/card-quarantine"

    def test_card_settings_do_not_store_the_shared_keys(self, cfg_path, root) -> None:
        from duplicate_finder.core import parameters

        fresh = AppState(master=root)
        fresh.duplicate_threshold.set("0.25")
        fresh.duplicate_quarantine_dir.set("D:/card-quarantine")

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, cfg_path, root) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "duplicate_exact_mode": "only",
                        "duplicate_threshold": "0.25",
                        "duplicate_disposition": "delete",
                        "duplicate_quarantine_dir": "D:/old-quarantine",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState(master=root)

        assert fresh.duplicate_exact_mode.get() == "only"
        assert fresh.duplicate_threshold.get() == "0.25"
        assert fresh.duplicate_disposition.get() == "delete"
        assert fresh.duplicate_quarantine_dir.get() == "D:/old-quarantine"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["duplicate_exact_mode"] == "only"
        assert data["duplicate_threshold"] == "0.25"
        assert data["duplicate_disposition"] == "delete"
        assert data["duplicate_quarantine_dir"] == "D:/old-quarantine"
        for key in (
            "duplicate_exact_mode",
            "duplicate_threshold",
            "duplicate_disposition",
            "duplicate_quarantine_dir",
        ):
            assert key not in data["card_settings"]

    def test_the_four_state_variables_are_declared_external(self) -> None:
        from duplicate_finder.core import parameters

        assert set(parameters.EXTERNAL_CARD_SETTINGS) <= set(
            AppState.external_card_setting_names
        )
        for name in parameters.EXTERNAL_CARD_SETTINGS:
            assert AppState.external_card_setting_aliases[name] == name


class TestArtworkExtractorSharedPreferences:
    """Changed in 4.1.0: W4-10 gives Artwork Extractor one saved store (D3)."""

    def test_saved_values_seed_a_fresh_card_state(self, cfg_path, root) -> None:
        from artwork_extractor.utils import config as prefs

        prefs.save_recursive(True)
        prefs.save_sidecar_name("saved")
        prefs.save_force(True)

        fresh = AppState(master=root)

        assert fresh.artwork_recursive.get() is True
        assert fresh.artwork_sidecar_name.get() == "saved"
        assert fresh.artwork_force.get() is True

    def test_a_card_change_saves_for_a_fresh_window(self, cfg_path, root) -> None:
        import tkinter as tk

        from artwork_extractor.utils import config as prefs
        from master_driver.ui.cards import artwork_card

        fresh = AppState(master=root)
        frame = tk.Frame(root)
        try:
            artwork_card.build(frame, fresh)
            fresh.artwork_recursive.set(True)
            fresh.artwork_sidecar_name.set("card")
            fresh.artwork_force.set(True)
        finally:
            frame.destroy()

        assert prefs.load_recursive() is True
        assert prefs.load_sidecar_name() == "card"
        assert prefs.load_force() is True

    def test_card_settings_do_not_store_the_shared_keys(self, cfg_path, root) -> None:
        from artwork_extractor.core import parameters

        fresh = AppState(master=root)
        fresh.artwork_recursive.set(True)
        fresh.artwork_sidecar_name.set("card")
        fresh.artwork_force.set(True)

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, cfg_path, root) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "artwork_recursive": True,
                        "artwork_sidecar_name": "old",
                        "artwork_force": True,
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState(master=root)

        assert fresh.artwork_recursive.get() is True
        assert fresh.artwork_sidecar_name.get() == "old"
        assert fresh.artwork_force.get() is True

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["artwork_recursive"] is True
        assert data["artwork_sidecar_name"] == "old"
        assert data["artwork_force"] is True
        for key in (
            "artwork_recursive",
            "artwork_sidecar_name",
            "artwork_force",
        ):
            assert key not in data["card_settings"]

    def test_the_three_state_variables_are_declared_external(self) -> None:
        from artwork_extractor.core import parameters

        assert set(parameters.EXTERNAL_CARD_SETTINGS) <= set(
            AppState.external_card_setting_names
        )
        for name in parameters.EXTERNAL_CARD_SETTINGS:
            assert AppState.external_card_setting_aliases[name] == name


class TestCueSheetSharedPreferences:
    """Changed in 4.1.0: W4-11 gives CUE Sheet Generator one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(self, cfg_path, root) -> None:
        from cue_sheet.utils import config as cue_config

        suite_config._invalidate_cache()
        cue_config.save_sheet_file("D:/saved/album.cue")
        cue_config.save_album_title("Saved Album")
        cue_config.save_album_artist("Saved Artist")

        fresh = AppState(master=root)

        assert fresh.cue_sheet_output.get() == "D:/saved/album.cue"
        assert fresh.cue_sheet_album_title.get() == "Saved Album"
        assert fresh.cue_sheet_album_artist.get() == "Saved Artist"

    def test_a_card_edit_saves_to_the_shared_store(self, cfg_path, root) -> None:
        import tkinter as tk

        from cue_sheet.utils import config as prefs
        from master_driver.ui.cards import cue_sheet_card

        fresh = AppState(master=root)
        frame = tk.Frame(root)
        try:
            cue_sheet_card.build(frame, fresh)
            fresh.cue_sheet_output.set("D:/card/album.cue")
            fresh.cue_sheet_album_title.set("Card Album")
            fresh.cue_sheet_album_artist.set("Card Artist")
        finally:
            frame.destroy()

        assert prefs.load_sheet_file() == "D:/card/album.cue"
        assert prefs.load_album_title() == "Card Album"
        assert prefs.load_album_artist() == "Card Artist"

    def test_card_settings_do_not_store_the_shared_keys(self, cfg_path, root) -> None:
        from cue_sheet.core import parameters

        fresh = AppState(master=root)
        fresh.cue_sheet_output.set("D:/card/album.cue")
        fresh.cue_sheet_album_title.set("Card Album")
        fresh.cue_sheet_album_artist.set("Card Artist")

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, cfg_path, root) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "cue_sheet_output": "D:/old/album.cue",
                        "cue_sheet_album_title": "Old Album",
                        "cue_sheet_album_artist": "Old Artist",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState(master=root)

        assert fresh.cue_sheet_output.get() == "D:/old/album.cue"
        assert fresh.cue_sheet_album_title.get() == "Old Album"
        assert fresh.cue_sheet_album_artist.get() == "Old Artist"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["cue_sheet_output"] == "D:/old/album.cue"
        assert data["cue_sheet_album_title"] == "Old Album"
        assert data["cue_sheet_album_artist"] == "Old Artist"
        for key in (
            "cue_sheet_output",
            "cue_sheet_album_title",
            "cue_sheet_album_artist",
        ):
            assert key not in data["card_settings"]

    def test_the_three_state_variables_are_declared_external(self) -> None:
        from cue_sheet.core import parameters

        assert set(parameters.EXTERNAL_CARD_SETTINGS) <= set(
            AppState.external_card_setting_names
        )
        for name in parameters.EXTERNAL_CARD_SETTINGS:
            assert AppState.external_card_setting_aliases[name] == name


class TestPitchTimeSharedPreferences:
    """Changed in 4.1.0: W4-12 gives Pitch / Time one saved store (D3)."""

    def test_a_window_value_seeds_a_fresh_card_state(self, cfg_path, root) -> None:
        from pitch_time.utils import config as pitch_config

        suite_config._invalidate_cache()
        pitch_config.save_mode("pitch")
        pitch_config.save_rate("1.5")
        pitch_config.save_semitones("-3")

        fresh = AppState(master=root)

        assert fresh.pitch_time_mode.get() == "pitch"
        assert fresh.pitch_time_rate.get() == "1.5"
        assert fresh.pitch_time_semitones.get() == "-3"

    def test_a_card_edit_saves_to_the_shared_store(self, cfg_path, root) -> None:
        import tkinter as tk

        from master_driver.ui.cards import pitch_time_card
        from pitch_time.utils import config as prefs

        fresh = AppState(master=root)
        frame = tk.Frame(root)
        try:
            pitch_time_card.build(frame, fresh)
            fresh.pitch_time_mode.set("pitch")
            fresh.pitch_time_rate.set("1.750")
            fresh.pitch_time_semitones.set("-2.5")
        finally:
            frame.destroy()

        assert prefs.load_mode() == "pitch"
        assert prefs.load_rate() == "1.75"
        assert prefs.load_semitones() == "-2.5"

    def test_card_settings_do_not_store_the_shared_keys(self, cfg_path, root) -> None:
        from pitch_time.core import parameters

        fresh = AppState(master=root)
        fresh.pitch_time_mode.set("pitch")
        fresh.pitch_time_rate.set("1.5")
        fresh.pitch_time_semitones.set("-3")

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))

        for key in parameters.EXTERNAL_CARD_SETTINGS:
            assert key not in data.get("card_settings", {})

    def test_old_nested_card_values_are_migrated(self, cfg_path, root) -> None:
        cfg_path.write_text(
            json.dumps(
                {
                    "card_settings": {
                        "pitch_time_mode": "pitch",
                        "pitch_time_rate": "1.5",
                        "pitch_time_semitones": "-3",
                    }
                }
            ),
            encoding="utf-8",
        )
        suite_config._invalidate_cache()

        fresh = AppState(master=root)

        assert fresh.pitch_time_mode.get() == "pitch"
        assert fresh.pitch_time_rate.get() == "1.5"
        assert fresh.pitch_time_semitones.get() == "-3"

        suite_config.save_card_settings(fresh)
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert data["pitch_time_mode"] == "pitch"
        assert data["pitch_time_rate"] == "1.5"
        assert data["pitch_time_semitones"] == "-3"
        for key in (
            "pitch_time_mode",
            "pitch_time_rate",
            "pitch_time_semitones",
        ):
            assert key not in data["card_settings"]

    def test_the_three_state_variables_are_declared_external(self) -> None:
        from pitch_time.core import parameters

        assert set(parameters.EXTERNAL_CARD_SETTINGS) <= set(
            AppState.external_card_setting_names
        )
        for name in parameters.EXTERNAL_CARD_SETTINGS:
            assert AppState.external_card_setting_aliases[name] == name
