# Changed in 2.4.0: duplicate dispositions and ASX stubs.
"""
app_state.py — Single container for all Master Driver tk variables.

Passing this object as a dependency instead of 'self' makes each UI card
and runner function explicit about what state it touches.

Changed in 4.1.0: W4-9 moves the Library Statistics card settings into the
shared tool store, seeded from ``library_stats.utils.config`` and excluded
from nested card settings.
Changed in 4.1.0: W4-12 moves the Pitch / Time mode and slider settings into
the shared tool store, seeded from ``pitch_time.utils.config`` and excluded
from nested card settings.

Changed in 1.0.1: removes the unused ``library_stats_completeness``/``_detail`` toggle
keys.

Changed in 1.2.0: adds the fingerprinter MusicBrainz / ISRC toggles.
Changed in 3.2.0: adds ``fingerprinter_recursive`` and ``rg_recursive``, the
ENRICH cards' *Include subfolders* switches, both off by default (REC-2).
Changed in 3.8.0: adds ``rg_tag_mode``, the ReplayGain card's tag format
(``auto``, ``replaygain`` or ``r128``, plan WP-11).
Changed in 1.3.0: adds the Spectral Viewer option variables (PLAN D42).
Changed in 1.4.0: the five worker-count variables default to
``default_max_workers()`` instead of a literal "4" (PLAN D56).
Changed in 1.4.1: the five utility-toggle property aliases say which
``module_toggles`` entry they return (PLAN D98).
Changed in 2.0.0: adds the Stem Separator's destination, model, device, mix
and per-stem selection variables (Sprint 6, Item 6.1).
Changed in 2.1.0: toggles are generated for ``registry.driver_manifests`` rather
than ``registry.all``, so a plugin tool that ships only a CLI entry point gets no
toggle (Sprint 7, Item 7.1).

Changed in 2.6.0: carries the Duplicate Finder's exact-matching choice (F-E9).
Changed in 2.6.0: carries the Artwork Extractor's sidecar options (F-E10
follow-up).  Its module toggle comes from the registry like every tool's.
Changed in 2.6.0: ``bpm_duration`` starts at the shared
``DEFAULT_BPM_ANALYSIS_SECONDS``, the window the GUI and the CLI use (D139).
Changed in 2.6.0: ``key_duration`` and ``mood_duration`` start at the shared
``DEFAULT_ANALYSIS_SECONDS``, the window both CLIs and GUIs use (D140).

Changed in 2.3.0: carries the duplicate_finder and restoration module toggles (F-02,
F-08a).

Changed in 4.1.0: W4-4 seeds the Audio Joiner's five settings from the shared
saved store and marks them external to the nested card settings, so the window
and card read and write one saved value per setting (D3).

Changed in 2.3.1 (U-03, released in 2.6.0): the five DSP tools' option variables
(``declick_*``, ``trimmer_*``, ``nr_*``, ``enhancer_*``, ``normalizer_*``) go with
their cards; the toggles follow ``driver_manifests``, so they go too.
Changed in 2.7.0: the Pitch / Time card's controls (F-S4).

Changed in 2.8.0: the denoiser's amount variable is gone.

Changed in 3.2.0: the Audio Refinery's scan scope joins the tool option
variables, built from ``DEFAULT_RECURSIVE_SCAN`` and never persisted (REC-3).
Changed in 3.2.0: the ENRICH tab's global *Include subfolders* switch, which
drives every enrich card's own scope variable like SELECT ALL drives their
module toggles (Q-2 follow-up).

Changed in 3.4.0: every utility card's variables match its window's controls —
the Spectral Repair selection, the Track Splitter naming pattern, the CUE Sheet
fields, the Library Statistics scan modes and Camelot tick, the Tag Field
Updater filename source, the Spectrum Viewer colour map, and the File
Reorganizer's pre-filled pattern templates.

Changed in 3.4.0: ``CARD_SETTING_NAMES`` lists every card variable the batch
reads, so ``suite_config`` saves and restores them between sessions.
Changed in 3.6.0: adds the Waveform Editor card's controls (WP-1).
Changed in 3.6.0: adds the Restoration card's ordered ``restore_stages`` field
(WP-3).
Changed in 3.7.0: adds the Stem Separator card's guitar, piano, two-stem,
format, bit-depth and sample-rate controls (WP-6).
Changed in 4.1.0: W4-1 seeds all nine Restoration settings from the shared
saved store and marks them external to the nested card settings.
Changed in 4.1.0: W4-2 seeds all seven Spectral Repair settings from the
shared saved store and marks them external to the nested card settings.
Changed in 4.1.0: W3-10 seeds Genre Sync's scope from the shared store and
declares it externally saved with its legacy card alias.
Changed in 4.1.0: the five Channel Tools, four File Reorganizer, seven Track
Splitter, nine CD Ripper and two Album Art Normalizer variables are seeded from
each tool's shared saved preferences and declared externally persisted, so the
card and the window open on one shared value (D3, CT-5, W2-1, W2-2, W2-3,
W2-4).
Changed in 4.1.0: the Audio Fingerprinter gains the ISRC submission and Album
Match switches, the masked MusicBrainz token and status variables, and seeds
its scope, release region and maximum analysis length from the shared store
(D3, W2-6).  The maximum-length seed corrects the old card's rounded 121 to
the 120-second default.
Changed in 4.1.0: all fourteen Music Format Converter variables seed from the
converter's shared store and are declared externally saved, and the initial
format list excludes unsupported outputs (audit).
Changed in 4.1.0: all twelve non-credential Audio Fingerprinter variables
seed from the tool's shared store and are declared externally saved (audit).
Changed in 4.1.0: the four Metadata Scrubber switches seed from the tool's
shared store and are declared externally saved, with aliases for their old
nested card settings (PLAN_2026-12-26_parameter_consistency.md W3-1).
Changed in 4.1.0: the four ReplayGain Analyzer settings seed from the tool's
shared store, gain the ``rg_apply_gain`` switch and are declared externally
saved with aliases for their old nested card settings (W3-2).
Changed in 4.1.0: Album Genre Tagger's coverage and scope seed from the tool's
shared store and are declared externally saved with aliases for their old
nested card settings (W3-3).
Changed in 4.1.0: Album Art Sync's scope, embedded resolution, minimum image
dimension, album match threshold and purge switch seed from the tool's shared
store and are declared externally saved with aliases for their old nested card
settings (W3-4).
Changed in 4.1.0: BPM Analyzer's range, duration, parallel switch, worker count
and scope seed from the tool's shared store and are declared externally saved
with aliases for their old nested card settings (W3-5).
Changed in 4.1.0: Key Detector's scope, duration, parallel switch and worker
count seed from the tool's shared store and are declared externally saved with
aliases for their old nested card settings (W3-6).
Changed in 4.1.0: Mood Analyzer's scope, duration, parallel switch and worker
count seed from the tool's shared store and are declared externally saved with
aliases for their old nested card settings (W3-7).
Changed in 4.1.0: Lyrics Manager's scope, provider, timeout, skip-existing
rule, unsynced fallback, parallel switch and worker count seed from the tool's
shared store and are declared externally saved with aliases for their old
nested card settings (W3-8).
Changed in 4.1.0: Tempo Analyzer's naming scheme and scope seed from the tool's
shared store and are declared externally saved with aliases for their old
nested card settings (W3-9).
Changed in 4.1.0: Tag Field Updater's rule template, saved group, filename
mode, pattern text and blank-fill mode seed from the tool's shared store and
are declared externally saved with aliases for their old nested card settings
(W4-3).
Changed in 4.1.0: the Waveform Editor's four batch settings seed from the
shared store and are declared externally saved with aliases for their old
nested card settings (W4-6).
Changed in 4.1.0: W4-7 seeds the seven Spectral Viewer settings from the shared
saved store and declares them externally saved with aliases for their old
nested card settings.
Changed in 4.1.0: W4-8 seeds the four Duplicate Finder settings from the shared
saved store and declares them externally saved with aliases for their old
nested card settings.
Changed in 4.1.0: W4-10 seeds the three Artwork Extractor settings from the
shared saved store and declares them externally saved with aliases for their
old nested card settings.
Changed in 4.1.0: W4-14 seeds the ASX Playlist Extractor scope from the shared
saved store and declares it externally saved with its alias.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from album_art_normalizer.core.parameters import (
    EXTERNAL_CARD_SETTINGS as ALBUM_ART_NORMALIZER_EXTERNAL_CARD_SETTINGS,
)
from album_art_normalizer.utils import config as album_art_normalizer_config
from album_art_sync.core.parameters import (
    CARD_SETTING_ALIASES as ALBUM_ART_SYNC_CARD_SETTING_ALIASES,
)
from album_art_sync.core.parameters import (
    EXTERNAL_CARD_SETTINGS as ALBUM_ART_SYNC_EXTERNAL_CARD_SETTINGS,
)
from album_art_sync.utils import config as album_art_sync_config
from album_genre_tagger.core.parameters import (
    CARD_SETTING_ALIASES as ALBUM_GENRE_CARD_SETTING_ALIASES,
)
from album_genre_tagger.core.parameters import (
    EXTERNAL_CARD_SETTINGS as ALBUM_GENRE_EXTERNAL_CARD_SETTINGS,
)
from album_genre_tagger.utils import config as album_genre_config
from artwork_extractor.core.parameters import (
    CARD_SETTING_ALIASES as ARTWORK_CARD_SETTING_ALIASES,
)
from artwork_extractor.core.parameters import (
    EXTERNAL_CARD_SETTINGS as ARTWORK_EXTERNAL_CARD_SETTINGS,
)
from artwork_extractor.utils import config as artwork_config
from asx_extractor.core.parameters import (
    CARD_SETTING_ALIASES as ASX_CARD_SETTING_ALIASES,
)
from asx_extractor.core.parameters import (
    EXTERNAL_CARD_SETTINGS as ASX_EXTERNAL_CARD_SETTINGS,
)
from asx_extractor.utils import config as asx_config
from audio_fingerprinter.core.parameters import (
    CARD_SETTING_ALIASES as FINGERPRINTER_CARD_SETTING_ALIASES,
)
from audio_fingerprinter.core.parameters import (
    EXTERNAL_CARD_SETTINGS as FINGERPRINTER_EXTERNAL_CARD_SETTINGS,
)
from audio_fingerprinter.utils import api_key as fingerprinter_api_key_store
from audio_fingerprinter.utils import prefs as fingerprinter_prefs
from audio_joiner.core.parameters import (
    CARD_SETTING_ALIASES as AUDIO_JOINER_CARD_SETTING_ALIASES,
)
from audio_joiner.core.parameters import (
    EXTERNAL_CARD_SETTINGS as AUDIO_JOINER_EXTERNAL_CARD_SETTINGS,
)
from audio_joiner.utils import config as audio_joiner_config
from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN
from audio_suite_shared.tool_plugin import get_registry
from bpm_analyzer.core.parameters import (
    CARD_SETTING_ALIASES as BPM_CARD_SETTING_ALIASES,
)
from bpm_analyzer.core.parameters import (
    EXTERNAL_CARD_SETTINGS as BPM_EXTERNAL_CARD_SETTINGS,
)
from bpm_analyzer.utils import config as bpm_config
from cd_ripper.core import cd_ripper_config
from cd_ripper.core.parameters import (
    EXTERNAL_CARD_SETTINGS as CD_RIPPER_EXTERNAL_CARD_SETTINGS,
)
from channel_tools.core.parameters import (
    EXTERNAL_CARD_SETTINGS as CHANNEL_TOOLS_EXTERNAL_CARD_SETTINGS,
)
from channel_tools.utils import config as channel_tools_config
from cue_sheet.core.parameters import (
    CARD_SETTING_ALIASES as CUE_SHEET_CARD_SETTING_ALIASES,
)
from cue_sheet.core.parameters import (
    EXTERNAL_CARD_SETTINGS as CUE_SHEET_EXTERNAL_CARD_SETTINGS,
)
from cue_sheet.utils import config as cue_sheet_config
from duplicate_finder.core.parameters import (
    CARD_SETTING_ALIASES as DUPLICATE_FINDER_CARD_SETTING_ALIASES,
)
from duplicate_finder.core.parameters import (
    EXTERNAL_CARD_SETTINGS as DUPLICATE_FINDER_EXTERNAL_CARD_SETTINGS,
)
from duplicate_finder.utils import config as duplicate_finder_config
from file_reorganizer.core.parameters import (
    CARD_SETTING_ALIASES as FILE_REORGANIZER_CARD_SETTING_ALIASES,
)
from file_reorganizer.core.parameters import (
    EXTERNAL_CARD_SETTINGS as FILE_REORGANIZER_EXTERNAL_CARD_SETTINGS,
)
from file_reorganizer.utils import config as file_reorganizer_config
from genre_sync.core.parameters import (
    CARD_SETTING_ALIASES as GENRE_SYNC_CARD_SETTING_ALIASES,
)
from genre_sync.core.parameters import (
    EXTERNAL_CARD_SETTINGS as GENRE_SYNC_EXTERNAL_CARD_SETTINGS,
)
from genre_sync.utils import config as genre_sync_config
from key_detector.core.parameters import (
    CARD_SETTING_ALIASES as KEY_CARD_SETTING_ALIASES,
)
from key_detector.core.parameters import (
    EXTERNAL_CARD_SETTINGS as KEY_EXTERNAL_CARD_SETTINGS,
)
from key_detector.utils import config as key_config
from library_stats.core.parameters import (
    CARD_SETTING_ALIASES as LIBRARY_STATS_CARD_SETTING_ALIASES,
)
from library_stats.core.parameters import (
    EXTERNAL_CARD_SETTINGS as LIBRARY_STATS_EXTERNAL_CARD_SETTINGS,
)
from library_stats.utils import config as library_stats_config
from lyrics_manager.core.parameters import (
    CARD_SETTING_ALIASES as LYRICS_CARD_SETTING_ALIASES,
)
from lyrics_manager.core.parameters import (
    EXTERNAL_CARD_SETTINGS as LYRICS_EXTERNAL_CARD_SETTINGS,
)
from lyrics_manager.utils import config as lyrics_config
from metadata_scrubber.core.parameters import (
    CARD_SETTING_ALIASES as METADATA_SCRUBBER_CARD_SETTING_ALIASES,
)
from metadata_scrubber.core.parameters import (
    EXTERNAL_CARD_SETTINGS as METADATA_SCRUBBER_EXTERNAL_CARD_SETTINGS,
)
from metadata_scrubber.utils import config as metadata_scrubber_config
from mood_analyzer.core.parameters import (
    CARD_SETTING_ALIASES as MOOD_CARD_SETTING_ALIASES,
)
from mood_analyzer.core.parameters import (
    EXTERNAL_CARD_SETTINGS as MOOD_EXTERNAL_CARD_SETTINGS,
)
from mood_analyzer.utils import config as mood_config
from music_format_converter.core.formats import (
    ALL_OUTPUT_FORMATS as CONVERTER_ALL_OUTPUT_FORMATS,
)
from music_format_converter.core.formats import (
    LOSSLESS_FORMATS as CONVERTER_LOSSLESS_FORMATS,
)
from music_format_converter.core.formats import (
    LOSSY_FORMATS as CONVERTER_LOSSY_FORMATS,
)
from music_format_converter.core.parameters import (
    EXTERNAL_CARD_SETTINGS as CONVERTER_EXTERNAL_CARD_SETTINGS,
)
from music_format_converter.utils import config as converter_config
from pitch_time.core.parameters import (
    CARD_SETTING_ALIASES as PITCH_TIME_CARD_SETTING_ALIASES,
)
from pitch_time.core.parameters import (
    EXTERNAL_CARD_SETTINGS as PITCH_TIME_EXTERNAL_CARD_SETTINGS,
)
from pitch_time.utils import config as pitch_time_config
from replaygain_analyzer.core.parameters import (
    CARD_SETTING_ALIASES as REPLAYGAIN_CARD_SETTING_ALIASES,
)
from replaygain_analyzer.core.parameters import (
    EXTERNAL_CARD_SETTINGS as REPLAYGAIN_EXTERNAL_CARD_SETTINGS,
)
from replaygain_analyzer.utils import config as replaygain_config
from restoration.core.parameters import (
    CARD_SETTING_ALIASES as RESTORATION_CARD_SETTING_ALIASES,
)
from restoration.core.parameters import (
    EXTERNAL_CARD_SETTINGS as RESTORATION_EXTERNAL_CARD_SETTINGS,
)
from restoration.utils import config as restoration_config
from spectral_repair.core.parameters import (
    CARD_SETTING_ALIASES as SPECTRAL_REPAIR_CARD_SETTING_ALIASES,
)
from spectral_repair.core.parameters import (
    EXTERNAL_CARD_SETTINGS as SPECTRAL_REPAIR_EXTERNAL_CARD_SETTINGS,
)
from spectral_repair.utils import config as spectral_repair_config
from spectral_viewer.core.parameters import (
    CARD_SETTING_ALIASES as SPECTRAL_VIEWER_CARD_SETTING_ALIASES,
)
from spectral_viewer.core.parameters import (
    EXTERNAL_CARD_SETTINGS as SPECTRAL_VIEWER_EXTERNAL_CARD_SETTINGS,
)
from spectral_viewer.utils import config as spectral_viewer_config
from stem_separator.core.parameters import (
    CARD_SETTING_ALIASES as STEM_SEPARATOR_CARD_SETTING_ALIASES,
)
from stem_separator.core.parameters import (
    EXTERNAL_CARD_SETTINGS as STEM_SEPARATOR_EXTERNAL_CARD_SETTINGS,
)
from stem_separator.utils import config as stem_separator_config
from tag_field_updater.core.parameters import (
    CARD_SETTING_ALIASES as TAG_FIELD_UPDATER_CARD_SETTING_ALIASES,
)
from tag_field_updater.core.parameters import (
    EXTERNAL_CARD_SETTINGS as TAG_FIELD_UPDATER_EXTERNAL_CARD_SETTINGS,
)
from tag_field_updater.utils import config as tag_field_updater_config
from tempo_analyzer.core.parameters import (
    CARD_SETTING_ALIASES as TEMPO_CARD_SETTING_ALIASES,
)
from tempo_analyzer.core.parameters import (
    EXTERNAL_CARD_SETTINGS as TEMPO_EXTERNAL_CARD_SETTINGS,
)
from tempo_analyzer.utils import config as tempo_config
from track_splitter.core.parameters import (
    EXTERNAL_CARD_SETTINGS as TRACK_SPLITTER_EXTERNAL_CARD_SETTINGS,
)
from track_splitter.utils import config as track_splitter_config
from waveform_editor.core.parameters import (
    CARD_SETTING_ALIASES as WAVEFORM_EDITOR_CARD_SETTING_ALIASES,
)
from waveform_editor.core.parameters import (
    EXTERNAL_CARD_SETTINGS as WAVEFORM_EDITOR_EXTERNAL_CARD_SETTINGS,
)
from waveform_editor.utils import config as waveform_editor_config

#: Every card variable the batch reads.  ``suite_config`` saves these values
#: and restores them on the next launch; a missing key keeps the default.
CARD_SETTING_NAMES: tuple[str, ...] = (
    # Enrich cards
    "scrubber_preserve_lyrics",
    "scrubber_preserve_album_artist",
    "scrubber_preserve_embedded_art",
    "scrubber_recursive",
    "rg_lufs",
    "rg_recursive",
    "rg_tag_mode",
    "rg_apply_gain",
    "bpm_range_min",
    "bpm_range_max",
    "bpm_duration",
    "bpm_parallel",
    "bpm_workers",
    "bpm_recursive",
    "lyrics_provider",
    "lyrics_request_timeout",
    "lyrics_skip_existing",
    "lyrics_plain_fallback",
    "lyrics_parallel",
    "lyrics_workers",
    "lyrics_recursive",
    "tempo_scheme",
    "tempo_recursive",
    "key_duration",
    "key_parallel",
    "key_workers",
    "key_recursive",
    "mood_duration",
    "mood_parallel",
    "mood_workers",
    "mood_recursive",
    "art_res",
    "art_purge",
    "art_min_dim",
    "art_match_threshold",
    "art_sync_recursive",
    "genre_sync_recursive",
    "fingerprinter_lookup",
    "fingerprinter_write_tags",
    "fingerprinter_write_mbids",
    "fingerprinter_mbid_region",
    "fingerprinter_musicbrainz",
    "fingerprinter_write_isrc",
    "fingerprinter_submit_isrc",
    "fingerprinter_album_mode",
    "fingerprinter_recursive",
    "fingerprinter_threshold",
    "fingerprinter_max_length",
    "fingerprinter_fpcalc",
    # Utility and artwork cards
    "converter_output_format",
    "converter_quality",
    "converter_delete_originals",
    "converter_output_dir",
    "converter_sample_rate",
    "converter_bit_depth",
    "converter_normalize_mp3",
    "converter_dither",
    "converter_bitrate_kbps",
    "converter_rate_mode",
    "converter_resampler",
    "converter_copy_stream",
    "converter_overwrite",
    "converter_target_lufs",
    "art_normalizer_size",
    "art_normalizer_recursive",
    "artwork_sidecar_name",
    "artwork_force",
    "artwork_recursive",
    "library_stats_incremental",
    "library_stats_camelot",
    "library_stats_export_csv",
    "library_stats_export_json",
    "library_stats_export_m3u",
    "library_stats_export_html",
    # Changed in 3.8.0: the Rekordbox XML collection export (WP-10).
    "library_stats_export_rekordbox",
    "spectral_output_dir",
    "spectral_n_fft",
    "spectral_db_range",
    "spectral_cmap",
    "spectral_start_s",
    "spectral_end_s",
    "spectral_max_freq",
    "spectral_repair_op",
    "spectral_repair_band",
    "spectral_repair_db",
    "spectral_repair_start",
    "spectral_repair_end",
    "spectral_repair_method",
    "spectral_repair_n_fft",
    # Changed in 3.6.0: the Waveform Editor card's settings.
    "waveform_edits",
    "waveform_output_dir",
    "waveform_format",
    "waveform_in_place",
    "file_reorg_output_dir",
    "file_reorg_action",
    "file_reorg_specific_pattern",
    "file_reorg_various_pattern",
    "cd_ripper_output_dir",
    "cd_ripper_format",
    "cd_ripper_quality",
    "cd_ripper_verify",
    "cd_ripper_read_mode",
    "cd_ripper_read_attempts",
    "cd_ripper_test_and_copy",
    "cd_ripper_tracks",
    "cd_ripper_cue",
    "stem_separator_output_dir",
    "stem_separator_model",
    "stem_separator_device",
    "stem_separator_mix",
    "stem_separator_vocals",
    "stem_separator_drums",
    "stem_separator_bass",
    "stem_separator_other",
    # Changed in 3.7.0: the six-stem, two-stem and output-format controls.
    "stem_separator_guitar",
    "stem_separator_piano",
    "stem_separator_two_stem",
    "stem_separator_format",
    "stem_separator_bit_depth",
    "stem_separator_sample_rate",
    "stem_recursive",
    "duplicate_threshold",
    "duplicate_quarantine_dir",
    "duplicate_disposition",
    "duplicate_exact_mode",
    "track_splitter_min_silence",
    "track_splitter_silence_db",
    "track_splitter_min_track",
    "track_splitter_boundary",
    "track_splitter_naming",
    "track_splitter_output_dir",
    "track_splitter_cue",
    "audio_joiner_order",
    "audio_joiner_output",
    "audio_joiner_gap_ms",
    "audio_joiner_crossfade_ms",
    "audio_joiner_copy",
    "cue_sheet_output",
    "cue_sheet_album_title",
    "cue_sheet_album_artist",
    "tag_field_updater_filename_mode",
    "tag_field_updater_patterns",
    "tag_field_updater_action_group",
    "tag_field_updater_only_fill_blanks",
    "tag_field_updater_rule_template",
    "pitch_time_mode",
    "pitch_time_rate",
    "pitch_time_semitones",
    "asx_recursive",
    "restoration_recursive",
    "restore_mode",
    "restore_stages",
    "restore_threshold",
    "restore_max_run",
    "restore_crackle_ratio",
    "restore_crackle_max_ms",
    "restore_wow_drift",
    "restore_dereverb_rt60",
    "channel_tools_recursive",
    "channel_tools_operation",
    "channel_tools_width",
    "channel_tools_source_channel",
    "channel_tools_invert",
    # Refine tab controls the batch reads
    "refinery_source",
    "refinery_output",
    "refinery_auto_start",
    "refinery_auto_end",
    "refinery_recursive",
)


class AppState:
    """All tkinter variables for the Master Driver, grouped logically."""

    card_setting_names: tuple[str, ...] = CARD_SETTING_NAMES
    external_card_setting_names: tuple[str, ...] = (
        ALBUM_ART_NORMALIZER_EXTERNAL_CARD_SETTINGS
        + ALBUM_ART_SYNC_EXTERNAL_CARD_SETTINGS
        + ARTWORK_EXTERNAL_CARD_SETTINGS
        + ASX_EXTERNAL_CARD_SETTINGS
        + BPM_EXTERNAL_CARD_SETTINGS
        + ALBUM_GENRE_EXTERNAL_CARD_SETTINGS
        + CUE_SHEET_EXTERNAL_CARD_SETTINGS
        + AUDIO_JOINER_EXTERNAL_CARD_SETTINGS
        + CD_RIPPER_EXTERNAL_CARD_SETTINGS
        + CHANNEL_TOOLS_EXTERNAL_CARD_SETTINGS
        + CONVERTER_EXTERNAL_CARD_SETTINGS
        + DUPLICATE_FINDER_EXTERNAL_CARD_SETTINGS
        + FILE_REORGANIZER_EXTERNAL_CARD_SETTINGS
        + FINGERPRINTER_EXTERNAL_CARD_SETTINGS
        + GENRE_SYNC_EXTERNAL_CARD_SETTINGS
        + KEY_EXTERNAL_CARD_SETTINGS
        + LIBRARY_STATS_EXTERNAL_CARD_SETTINGS
        + LYRICS_EXTERNAL_CARD_SETTINGS
        + METADATA_SCRUBBER_EXTERNAL_CARD_SETTINGS
        + MOOD_EXTERNAL_CARD_SETTINGS
        + PITCH_TIME_EXTERNAL_CARD_SETTINGS
        + REPLAYGAIN_EXTERNAL_CARD_SETTINGS
        + RESTORATION_EXTERNAL_CARD_SETTINGS
        + SPECTRAL_REPAIR_EXTERNAL_CARD_SETTINGS
        + SPECTRAL_VIEWER_EXTERNAL_CARD_SETTINGS
        + STEM_SEPARATOR_EXTERNAL_CARD_SETTINGS
        + TAG_FIELD_UPDATER_EXTERNAL_CARD_SETTINGS
        + TEMPO_EXTERNAL_CARD_SETTINGS
        + TRACK_SPLITTER_EXTERNAL_CARD_SETTINGS
        + WAVEFORM_EDITOR_EXTERNAL_CARD_SETTINGS
    )
    external_card_setting_aliases: dict[str, str] = {
        **ALBUM_ART_SYNC_CARD_SETTING_ALIASES,
        **ALBUM_GENRE_CARD_SETTING_ALIASES,
        **ARTWORK_CARD_SETTING_ALIASES,
        **ASX_CARD_SETTING_ALIASES,
        **BPM_CARD_SETTING_ALIASES,
        **CUE_SHEET_CARD_SETTING_ALIASES,
        **AUDIO_JOINER_CARD_SETTING_ALIASES,
        **DUPLICATE_FINDER_CARD_SETTING_ALIASES,
        **FILE_REORGANIZER_CARD_SETTING_ALIASES,
        **FINGERPRINTER_CARD_SETTING_ALIASES,
        **GENRE_SYNC_CARD_SETTING_ALIASES,
        **KEY_CARD_SETTING_ALIASES,
        **LIBRARY_STATS_CARD_SETTING_ALIASES,
        **LYRICS_CARD_SETTING_ALIASES,
        **METADATA_SCRUBBER_CARD_SETTING_ALIASES,
        **MOOD_CARD_SETTING_ALIASES,
        **PITCH_TIME_CARD_SETTING_ALIASES,
        **REPLAYGAIN_CARD_SETTING_ALIASES,
        **RESTORATION_CARD_SETTING_ALIASES,
        **SPECTRAL_REPAIR_CARD_SETTING_ALIASES,
        **SPECTRAL_VIEWER_CARD_SETTING_ALIASES,
        **STEM_SEPARATOR_CARD_SETTING_ALIASES,
        **TAG_FIELD_UPDATER_CARD_SETTING_ALIASES,
        **TEMPO_CARD_SETTING_ALIASES,
        **WAVEFORM_EDITOR_CARD_SETTING_ALIASES,
    }
    """All tkinter variables for the Master Driver, grouped logically.

    Args:
        master: Optional widget/root to bind tk variables to.  ``None``
            uses tkinter's default root (normal in a single-root app).  Pass
            it when several Tk roots coexist (e.g. in UI tests) so the mode
            variables live in the same interpreter as the widgets that
            display them.
    """

    def _init_cue_sheet(self, master: tk.Misc | None) -> None:
        """Create the CUE Sheet Generator card's saved settings.

        Kept out of ``__init__`` so that method stays inside its statement
        budget as tools are added.

        Args:
            master: The Tk master the variables are bound to.
        """
        # Changed in 4.1.0: W4-11 seeds all three settings from the shared
        # saved store, so the card opens on what the window saved (D3).
        self.cue_sheet_output = tk.StringVar(
            master, value=cue_sheet_config.load_sheet_file()
        )
        self.cue_sheet_album_title = tk.StringVar(
            master, value=cue_sheet_config.load_album_title()
        )
        self.cue_sheet_album_artist = tk.StringVar(
            master, value=cue_sheet_config.load_album_artist()
        )

    def _init_pitch_time(self, master: tk.Misc | None) -> None:
        """Create the Pitch / Time card's saved settings.

        Kept out of ``__init__`` so that method stays inside its statement
        budget as tools are added.

        Args:
            master: The Tk master the variables are bound to.
        """
        # Changed in 4.1.0: W4-12 seeds all three settings from the shared
        # saved store, so the card opens on what the window saved (D3).
        self.pitch_time_mode = tk.StringVar(master, value=pitch_time_config.load_mode())
        self.pitch_time_rate = tk.StringVar(master, value=pitch_time_config.load_rate())
        self.pitch_time_semitones = tk.StringVar(
            master, value=pitch_time_config.load_semitones()
        )

    def _init_audio_joiner(self, master: tk.Misc | None) -> None:
        """Create the Audio Joiner card's saved settings.

        Kept out of ``__init__`` so that method stays inside its statement
        budget as tools are added.

        Args:
            master: The Tk master the variables are bound to.
        """
        # Changed in 4.1.0: W4-4 seeds all five settings from the shared saved
        # store, so the card opens on what the window saved (D3).
        self.audio_joiner_order = tk.StringVar(
            master, value=audio_joiner_config.load_order()
        )
        self.audio_joiner_output = tk.StringVar(
            master, value=audio_joiner_config.load_output()
        )
        self.audio_joiner_gap_ms = tk.StringVar(
            master, value=audio_joiner_config.load_gap_ms()
        )
        self.audio_joiner_crossfade_ms = tk.StringVar(
            master, value=audio_joiner_config.load_crossfade_ms()
        )
        self.audio_joiner_copy = tk.BooleanVar(
            master, value=audio_joiner_config.load_copy()
        )

    def _init_tag_field_updater(self, master: tk.Misc | None) -> None:
        """Create the Tag Field Updater card's saved settings.

        Kept out of ``__init__`` so that method stays inside its statement
        budget as tools are added.

        Args:
            master: The Tk master the variables are bound to.
        """
        # Changed in 3.4.0: the window's Tag from Filenames block; Changed in
        # 3.8.0: a saved rule template is the third source (WP-8).
        # Changed in 4.1.0: W4-3 seeds all five settings from the shared saved
        # store, so the card opens on what the window saved and both pattern
        # editors open on the full default pattern set.
        self.tag_field_updater_rule_template = tk.StringVar(
            master, value=tag_field_updater_config.load_selected_template()
        )
        self.tag_field_updater_action_group = tk.StringVar(
            master, value=tag_field_updater_config.load_selected_group()
        )
        self.tag_field_updater_filename_mode = tk.BooleanVar(
            master, value=tag_field_updater_config.load_filename_mode()
        )
        self.tag_field_updater_patterns = tk.StringVar(
            master, value=tag_field_updater_config.load_patterns()
        )
        self.tag_field_updater_only_fill_blanks = tk.BooleanVar(
            master, value=tag_field_updater_config.load_only_fill_blanks()
        )

    def _init_spectral_repair(self, master: tk.Misc | None) -> None:
        """Create the Spectral Repair card's saved settings.

        Kept out of ``__init__`` so that method stays inside its statement
        budget as tools are added.

        Args:
            master: The Tk master the variables are bound to.
        """
        # Changed in 3.0.0: the editor's saved operation (F-M2 order #5).
        # Changed in 3.4.0: the selection the window shows — its edges, the
        # heal method and the analysis window — reaches the batch too.
        # Changed in 4.1.0: W4-2 seeds all seven settings from the shared saved
        # store, so the card opens on what the window saved.
        self.spectral_repair_op = tk.StringVar(
            master, value=spectral_repair_config.load_operation()
        )
        self.spectral_repair_band = tk.StringVar(
            master, value=spectral_repair_config.load_band()
        )
        self.spectral_repair_db = tk.StringVar(
            master, value=spectral_repair_config.load_attenuation()
        )
        self.spectral_repair_start = tk.StringVar(
            master, value=spectral_repair_config.load_start()
        )
        self.spectral_repair_end = tk.StringVar(
            master, value=spectral_repair_config.load_end()
        )
        self.spectral_repair_method = tk.StringVar(
            master, value=spectral_repair_config.load_method()
        )
        self.spectral_repair_n_fft = tk.StringVar(
            master, value=spectral_repair_config.load_n_fft()
        )

    def _init_waveform_editor(self, master: tk.Misc | None) -> None:
        """Create the Waveform Editor card's saved controls.

        Kept out of ``__init__`` so that method stays inside its statement
        budget as tools are added.

        Args:
            master: The Tk master the variables are bound to.
        """
        # Changed in 3.6.0: the card's edit script, output folder, format and
        # in-place switch (WP-1).
        # Changed in 4.1.0: W4-6 seeds all four settings from the shared saved
        # store, so the card opens on what the window saved (D3).
        self.waveform_edits = tk.StringVar(
            master, value=waveform_editor_config.load_edits()
        )
        self.waveform_output_dir = tk.StringVar(
            master, value=waveform_editor_config.load_output_dir()
        )
        self.waveform_format = tk.StringVar(
            master, value=waveform_editor_config.load_format()
        )
        self.waveform_in_place = tk.BooleanVar(
            master, value=waveform_editor_config.load_in_place()
        )

    def _init_stem_separator_vars(self, master: tk.Misc | None) -> None:
        """Create the Stem Separator card's variables on ``self``.

        Changed in 4.1.0: all fifteen settings seed from the shared saved
        store, so the card opens with the same choices as the window (W4-5).
        """
        self.stem_separator_output_dir = tk.StringVar(
            master, value=stem_separator_config.load_output_dir()
        )
        self.stem_separator_model = tk.StringVar(
            master, value=stem_separator_config.load_model()
        )
        self.stem_separator_device = tk.StringVar(
            master, value=stem_separator_config.load_device()
        )
        # Changed in 3.4.0: the sentence the window shows beside its device
        # row, filled by the card from the shared helper.
        self.stem_separator_device_status = tk.StringVar(master, value="")
        self.stem_separator_mix = tk.BooleanVar(
            master, value=stem_separator_config.load_mix()
        )
        self.stem_separator_vocals = tk.BooleanVar(
            master, value=stem_separator_config.load_vocals()
        )
        self.stem_separator_drums = tk.BooleanVar(
            master, value=stem_separator_config.load_drums()
        )
        self.stem_separator_bass = tk.BooleanVar(
            master, value=stem_separator_config.load_bass()
        )
        self.stem_separator_other = tk.BooleanVar(
            master, value=stem_separator_config.load_other()
        )
        # Changed in 3.7.0: guitar/piano match the window's default (ticked,
        # disabled for a four-stem model); the output choices match the tool.
        self.stem_separator_guitar = tk.BooleanVar(
            master, value=stem_separator_config.load_guitar()
        )
        self.stem_separator_piano = tk.BooleanVar(
            master, value=stem_separator_config.load_piano()
        )
        self.stem_separator_two_stem = tk.BooleanVar(
            master, value=stem_separator_config.load_two_stem()
        )
        self.stem_separator_format = tk.StringVar(
            master, value=stem_separator_config.load_format()
        )
        self.stem_separator_bit_depth = tk.StringVar(
            master, value=stem_separator_config.load_bit_depth()
        )
        self.stem_separator_sample_rate = tk.StringVar(
            master, value=stem_separator_config.load_sample_rate()
        )

    def __init__(self, master: tk.Misc | None = None) -> None:
        registry = get_registry()

        # ── Core controls ─────────────────────────────────────────────────────
        self.dir_path = tk.StringVar(master)
        self.global_mode = tk.StringVar(master, value="Dry Run")
        self.auto_start = tk.BooleanVar(master, value=False)
        self.auto_end = tk.BooleanVar(master, value=False)
        self.select_all_var = tk.BooleanVar(master, value=False)
        # Changed in 3.2.0: one master scope switch for the ENRICH tab.  It
        # writes the cards' own variables and is never persisted, so it starts
        # at the shared default like every card's scope (Q-2 follow-up).
        self.enrich_recursive = tk.BooleanVar(master, value=DEFAULT_RECURSIVE_SCAN)
        self.clear_logs_var = tk.BooleanVar(master, value=False)
        self.parallel_var = tk.BooleanVar(master, value=False)

        # ── Settings ──────────────────────────────────────────────────────────
        self.palette_var = tk.StringVar(master, value="Purple")
        self.theme_mode_var = tk.StringVar(master, value="Light")
        self.font_family_var = tk.StringVar(master, value="Arial")
        self.font_sizes_vars: dict[str, tk.IntVar] = {
            "Header": tk.IntVar(master, value=16),
            "Title_L": tk.IntVar(value=22),
            "Title": tk.IntVar(value=14),
            "Button": tk.IntVar(value=11),
            "Label": tk.IntVar(value=10),
            "Body": tk.IntVar(value=9),
            "Caption": tk.IntVar(master, value=8),
            "Micro": tk.IntVar(master, value=7),
            "Mono": tk.IntVar(master, value=9),
        }

        # ── Module activation toggles (auto-generated from registry) ─────────
        # ``driver_manifests`` excludes a plugin that ships only a CLI entry
        # point: the driver has no window to open for it, and a toggle whose
        # argument list is empty is exactly what the launch gate blocks (D128).
        self.module_toggles: dict[str, tk.BooleanVar] = {}
        for manifest in registry.driver_manifests:
            self.module_toggles[manifest.id] = tk.BooleanVar(
                master, value=manifest.default_on
            )

        # ── Per-module options ────────────────────────────────────────────────
        self._init_tool_option_vars(master)

        self.scrubber_preserve_lyrics = tk.BooleanVar(
            master, value=metadata_scrubber_config.load_preserve_lyrics()
        )
        self.scrubber_preserve_album_artist = tk.BooleanVar(
            master, value=metadata_scrubber_config.load_preserve_album_artist()
        )
        self.scrubber_preserve_embedded_art = tk.BooleanVar(
            master, value=metadata_scrubber_config.load_preserve_embedded_art()
        )

        # Changed in 4.1.0: W3-3 seeds Album Genre Tagger's coverage from the
        # shared saved store.
        self.album_genre_coverage = tk.StringVar(
            master, value=album_genre_config.load_min_coverage()
        )

        # Changed in 4.1.0: W3-2 seeds all four ReplayGain settings from the
        # shared saved store and adds the lossless MP3 gain switch.
        self.rg_lufs = tk.StringVar(master, value=replaygain_config.load_target_lufs())
        self.rg_recursive = tk.BooleanVar(
            master, value=replaygain_config.load_recursive()
        )
        self.rg_tag_mode = tk.StringVar(master, value=replaygain_config.load_tag_mode())
        self.rg_apply_gain = tk.BooleanVar(
            master, value=replaygain_config.load_apply_lossless_gain()
        )
        # Changed in 4.1.0: W3-5 seeds all six BPM settings from the shared
        # saved store.
        self.bpm_range_min = tk.StringVar(master, value=bpm_config.load_bpm_min())
        self.bpm_range_max = tk.StringVar(master, value=bpm_config.load_bpm_max())
        self.bpm_duration = tk.StringVar(master, value=bpm_config.load_duration())
        self.bpm_parallel = tk.BooleanVar(master, value=bpm_config.load_parallel())
        self.bpm_workers = tk.StringVar(master, value=bpm_config.load_workers())

        # Changed in 4.1.0: W3-8 seeds all seven Lyrics Manager settings from
        # the shared saved store, so the card opens on what the window saved.
        self.lyrics_provider = tk.StringVar(master, value=lyrics_config.load_provider())
        self.lyrics_request_timeout = tk.StringVar(
            master, value=lyrics_config.load_request_timeout()
        )
        self.lyrics_skip_existing = tk.BooleanVar(
            master, value=lyrics_config.load_skip_existing()
        )
        self.lyrics_plain_fallback = tk.BooleanVar(
            master, value=lyrics_config.load_plain_fallback()
        )

        # Changed in 4.1.0: W3-9 seeds Tempo Analyzer's naming scheme from the
        # shared saved store, so the card opens on what the window saved.
        self.tempo_scheme = tk.StringVar(master, value=tempo_config.load_scheme())

        # Changed in 4.1.0: W3-6 seeds Key Detector's four settings from the
        # shared saved store, so the card opens on what the window saved.
        self.key_duration = tk.StringVar(master, value=key_config.load_duration())

        self.lyrics_parallel = tk.BooleanVar(
            master, value=lyrics_config.load_parallel()
        )
        self.lyrics_workers = tk.StringVar(master, value=lyrics_config.load_workers())

        self.key_parallel = tk.BooleanVar(master, value=key_config.load_parallel())
        self.key_workers = tk.StringVar(master, value=key_config.load_workers())

        # Changed in 4.1.0: W3-7 seeds Mood Analyzer's four settings from the
        # shared saved store, so the card opens on what the window saved.
        self.mood_duration = tk.StringVar(master, value=mood_config.load_duration())
        self.mood_parallel = tk.BooleanVar(master, value=mood_config.load_parallel())
        self.mood_workers = tk.StringVar(master, value=mood_config.load_workers())

        # Changed in 4.1.0: W3-4 seeds Album Art Sync's four card settings from
        # the shared saved store.
        self.art_res = tk.StringVar(
            master, value=album_art_sync_config.load_embed_size()
        )
        self.art_purge = tk.BooleanVar(master, value=album_art_sync_config.load_purge())
        self.art_min_dim = tk.StringVar(
            master, value=album_art_sync_config.load_min_dimension()
        )
        self.art_match_threshold = tk.StringVar(
            master, value=album_art_sync_config.load_match_threshold()
        )

        # ── Utilities window controls ─────────────────────────────────────────
        self.converter_output_format = tk.StringVar(
            master, value=converter_config.load_output_format()
        )
        self.converter_quality = tk.StringVar(
            master, value=converter_config.load_quality()
        )
        self.converter_delete_originals = tk.BooleanVar(
            master, value=converter_config.load_delete_originals()
        )
        self.converter_output_dir = tk.StringVar(
            master, value=converter_config.load_output_dir()
        )
        # Widget references created later by the converter card; readers use
        # getattr(...) with a None default until the utilities window is built.
        self._converter_detected_label: tk.Label | None = None
        self._converter_format_menu: ttk.Combobox | None = None
        # Changed in 3.4.0: the Bit Depth slider, which only a WAV output uses.
        self._converter_bit_depth_menu: tk.Scale | None = None

        self.util_global_mode = tk.StringVar(master, value="Dry Run")
        self.util_auto_start = tk.BooleanVar(master, value=False)
        self.util_auto_end = tk.BooleanVar(master, value=False)
        self.util_select_all_var = tk.BooleanVar(master, value=False)
        self.util_clear_logs_var = tk.BooleanVar(master, value=False)

        # ── Format converter internal lists ───────────────────────────────────
        # Imported from music_format_converter rather than hardcoded so the
        # Master Driver dropdowns track the tool's own set (mp4/aiff/aif
        # included) and cannot drift again.
        self.converter_lossy_formats: list[str] = list(CONVERTER_LOSSY_FORMATS)
        self.converter_lossless_formats: list[str] = list(CONVERTER_LOSSLESS_FORMATS)
        self.converter_all_formats: list[str] = list(CONVERTER_ALL_OUTPUT_FORMATS)
        self.converter_available_formats: list[str] = list(self.converter_all_formats)

        # ── Audio Refinery controls ───────────────────────────────────────────
        self.refinery_source = tk.StringVar(master, value="")
        self.refinery_output = tk.StringVar(master, value="")
        self.refinery_auto_start = tk.BooleanVar(master, value=False)
        self.refinery_auto_end = tk.BooleanVar(master, value=False)
        self.refinery_select_all_var = tk.BooleanVar(master, value=False)

        # ── Fingerprinter controls ─────────────────────────────────────────────
        # Changed in 4.1.0: W2-6 seeds the shared scope and region from the one
        # store, moves an old plaintext card API key into the encrypted store
        # and adds the card's submission, album, token and status vars.
        fingerprinter_api_key_store.adopt_legacy_card_key()
        fingerprinter_prefs.adopt_legacy_card_max_length()
        self.fingerprinter_mbid_region = tk.StringVar(
            master, value=fingerprinter_prefs.load_mbid_region()
        )
        self.fingerprinter_recursive = tk.BooleanVar(
            master, value=fingerprinter_prefs.load_recursive()
        )
        (
            self.fingerprinter_lookup,
            self.fingerprinter_write_tags,
            self.fingerprinter_write_mbids,
            self.fingerprinter_musicbrainz,
            self.fingerprinter_write_isrc,
            self.fingerprinter_submit_isrc,
            self.fingerprinter_album_mode,
            self.fingerprinter_threshold,
            self.fingerprinter_max_length,
            self.fingerprinter_fpcalc,
            self.fingerprinter_api_key,
            self.fingerprinter_api_key_status,
            self.fingerprinter_mb_token,
            self.fingerprinter_mb_token_status,
        ) = (
            tk.BooleanVar(master, value=fingerprinter_prefs.load_lookup()),
            tk.BooleanVar(master, value=fingerprinter_prefs.load_write_tags()),
            tk.BooleanVar(master, value=fingerprinter_prefs.load_write_mbids()),
            tk.BooleanVar(master, value=fingerprinter_prefs.load_musicbrainz()),
            tk.BooleanVar(master, value=fingerprinter_prefs.load_write_isrc()),
            tk.BooleanVar(master, value=fingerprinter_prefs.load_submit_isrc()),
            tk.BooleanVar(master, value=fingerprinter_prefs.load_album_mode()),
            tk.StringVar(master, value=fingerprinter_prefs.load_threshold()),
            tk.StringVar(master, value=fingerprinter_prefs.load_max_length()),
            tk.StringVar(master, value=fingerprinter_prefs.load_fpcalc()),
            tk.StringVar(master, value=""),
            tk.StringVar(master, value=""),
            tk.StringVar(master, value=""),
            tk.StringVar(master, value=""),
        )

        # ── Converter extra controls ──────────────────────────────────────────
        # Changed in 3.4.0: the dither switch joins them, on by default like the
        # window's, so a cleared switch is the only one that sends --no-dither.
        # Changed in 3.6.0: adds Bitrate, Rate Mode, Resampler, Stream copy and
        # If Output Exists, read from the tool's shared option lists (WP-4).
        (
            self.converter_sample_rate,
            self.converter_bit_depth,
            self.converter_normalize_mp3,
            self.converter_dither,
            self.converter_bitrate_kbps,
            self.converter_rate_mode,
            self.converter_resampler,
            self.converter_copy_stream,
            self.converter_overwrite,
            self.converter_target_lufs,
        ) = (
            tk.StringVar(master, value=converter_config.load_sample_rate()),
            tk.StringVar(master, value=converter_config.load_bit_depth()),
            tk.BooleanVar(master, value=converter_config.load_normalize_mp3()),
            tk.BooleanVar(master, value=converter_config.load_dither()),
            tk.StringVar(master, value=converter_config.load_bitrate()),
            tk.StringVar(master, value=converter_config.load_rate_mode()),
            tk.StringVar(master, value=converter_config.load_resampler()),
            tk.BooleanVar(master, value=converter_config.load_copy_stream()),
            tk.StringVar(master, value=converter_config.load_card_overwrite()),
            tk.StringVar(master, value=converter_config.load_target_lufs_text()),
        )

        # ── Album Art Normalizer controls ─────────────────────────────────────
        # Changed in 4.1.0: W2-4 seeds the card from the one shared store.
        self.art_normalizer_size = tk.StringVar(
            master, value=album_art_normalizer_config.load_size()
        )

        # ── Library Stats controls ────────────────────────────────────────────
        # Changed in 4.1.0: W4-9 seeds the card from the one shared store.
        self.library_stats_incremental = tk.StringVar(
            master, value=library_stats_config.load_mode()
        )
        self.library_stats_camelot = tk.BooleanVar(
            master, value=library_stats_config.load_camelot()
        )
        self.library_stats_export_csv = tk.StringVar(
            master, value=library_stats_config.load_export_csv()
        )
        self.library_stats_export_json = tk.StringVar(
            master, value=library_stats_config.load_export_json()
        )
        self.library_stats_export_m3u = tk.StringVar(
            master, value=library_stats_config.load_export_m3u()
        )
        self.library_stats_export_html = tk.StringVar(
            master, value=library_stats_config.load_export_html()
        )
        self.library_stats_export_rekordbox = tk.StringVar(
            master, value=library_stats_config.load_export_rekordbox()
        )

        # Changed in 3.4.0: the colour map the window shows, and the time
        # window and frequency ceiling its two typed fields hold.
        # Changed in 4.1.0: W4-7 seeds all seven settings from the shared saved
        # store, so the card opens on what the window saved (D3).
        self.spectral_output_dir = tk.StringVar(
            master, value=spectral_viewer_config.load_output_dir()
        )
        self.spectral_n_fft = tk.StringVar(
            master, value=spectral_viewer_config.load_n_fft()
        )
        self.spectral_db_range = tk.StringVar(
            master, value=spectral_viewer_config.load_db_range()
        )
        self.spectral_cmap = tk.StringVar(
            master, value=spectral_viewer_config.load_cmap()
        )
        self.spectral_start_s = tk.StringVar(
            master, value=spectral_viewer_config.load_start_s()
        )
        self.spectral_end_s = tk.StringVar(
            master, value=spectral_viewer_config.load_end_s()
        )
        self.spectral_max_freq = tk.StringVar(
            master, value=spectral_viewer_config.load_max_freq()
        )

        self._init_spectral_repair(master)
        self._init_waveform_editor(master)

        # ── File Reorganizer controls ─────────────────────────────────────────
        # Changed in 3.4.0: both pattern editors start at the templates the
        # window pre-fills, so a batch that never edits them builds the same
        # tree a hand run does.
        # Changed in 4.1.0: W2-2 seeds the card from the one shared store.
        self.file_reorg_output_dir = tk.StringVar(
            master, value=file_reorganizer_config.load_dest_dir()
        )
        self.file_reorg_action = tk.StringVar(
            master, value=file_reorganizer_config.load_action()
        )
        self.file_reorg_specific_pattern = tk.StringVar(
            master, value=file_reorganizer_config.load_specific_pattern()
        )
        self.file_reorg_various_pattern = tk.StringVar(
            master, value=file_reorganizer_config.load_various_pattern()
        )

        # ── CD Ripper controls ────────────────────────────────────────────────
        # Changed in 3.4.0: the level the quality slider sets and the mode the
        # Verify Rips row selects.
        # Changed in 3.8.0: the low-level read mode, paranoid attempt count
        # and test-and-copy option the standalone Setup tab offers (WP-9).
        # Changed in 4.1.0: W2-3 seeds all nine variables from the one shared
        # store, so the card opens on what the window last saved and back.
        self.cd_ripper_output_dir = tk.StringVar(
            master, value=cd_ripper_config.get_output_dir()
        )
        self.cd_ripper_format = tk.StringVar(
            master, value=cd_ripper_config.load_format()
        )
        self.cd_ripper_quality = tk.StringVar(
            master, value=cd_ripper_config.load_quality()
        )
        self.cd_ripper_verify = tk.StringVar(
            master, value=cd_ripper_config.load_verify()
        )
        self.cd_ripper_read_mode = tk.StringVar(
            master, value=cd_ripper_config.load_read_mode()
        )
        self.cd_ripper_read_attempts = tk.StringVar(
            master, value=cd_ripper_config.load_read_attempts()
        )
        self.cd_ripper_test_and_copy = tk.BooleanVar(
            master, value=cd_ripper_config.load_test_and_copy()
        )
        self.cd_ripper_tracks = tk.StringVar(
            master, value=cd_ripper_config.load_tracks()
        )
        self.cd_ripper_cue = tk.BooleanVar(master, value=cd_ripper_config.load_cue())

        # ── Stem Separator controls ──────────────────────────────────────────
        self._init_stem_separator_vars(master)

        # ── Duplicate Finder controls ────────────────────────────────────────
        # Changed in 4.1.0: W4-8 seeds all four settings from the shared saved
        # store, so the card opens on what the window saved (D3).
        self.duplicate_threshold = tk.StringVar(
            master, value=duplicate_finder_config.load_threshold()
        )
        self.duplicate_quarantine_dir = tk.StringVar(
            master, value=duplicate_finder_config.load_quarantine_dir()
        )
        self.duplicate_disposition = tk.StringVar(
            master, value=duplicate_finder_config.load_disposition()
        )
        self.duplicate_exact_mode = tk.StringVar(
            master, value=duplicate_finder_config.load_exact_mode()
        )

    def _init_tool_option_vars(self, master: tk.Misc | None) -> None:
        """Create the option variables of the tools that take their own settings.

        Kept out of :meth:`__init__` so its statement count stays inside the
        lint budget as tools gain options.
        """
        # Changed in 4.1.0: W4-10 seeds all three Artwork Extractor settings
        # from the shared saved store, so the card opens on what the window
        # saved (D3).
        self.artwork_sidecar_name = tk.StringVar(
            master, value=artwork_config.load_sidecar_name()
        )
        self.artwork_force = tk.BooleanVar(master, value=artwork_config.load_force())
        self.artwork_recursive = tk.BooleanVar(
            master, value=artwork_config.load_recursive()
        )
        # Changed in 4.1.0: W4-5 seeds the Stem Separator scope from the shared
        # saved store, like the window.
        self.stem_recursive = tk.BooleanVar(
            master, value=stem_separator_config.load_recursive()
        )
        # Changed in 3.2.0: the Album Art Normalizer's card reads the same
        # default (REC-2).
        # Changed in 4.1.0: W2-4 seeds the scope from the shared saved store.
        self.art_normalizer_recursive = tk.BooleanVar(
            master, value=album_art_normalizer_config.load_recursive()
        )
        # Changed in 3.2.0: the Lyrics Manager's card reads the same
        # default (REC-2).
        # Changed in 4.1.0: W3-8 seeds the scope from the shared saved store.
        self.lyrics_recursive = tk.BooleanVar(
            master, value=lyrics_config.load_recursive()
        )
        # Changed in 4.1.0: W4-1 seeds the Restoration scope from the shared
        # saved store, so the card opens on what the window saved.
        self.restoration_recursive = tk.BooleanVar(
            master, value=restoration_config.load_recursive()
        )
        self.channel_tools_recursive = tk.BooleanVar(
            master, value=channel_tools_config.load_recursive()
        )
        # Changed in 4.1.0: W3-1 seeds the Metadata Scrubber's card scope from
        # the shared saved store instead of a fixed card variable.
        self.scrubber_recursive = tk.BooleanVar(
            master, value=metadata_scrubber_config.load_recursive()
        )
        # Changed in 3.2.0: the Refinery's scan scope (REC-3).  The Refine tab
        # embeds the tool's own Setup tab, so this is the one checkbox both
        # windows show; it is never persisted, like every other card's.
        self.refinery_recursive = tk.BooleanVar(master, value=DEFAULT_RECURSIVE_SCAN)
        # Changed in 3.2.0: the Album Genre Tagger's scope (Q-2 follow-up);
        # each visited folder stays its own album.
        # Changed in 4.1.0: W3-3 seeds the scope from the shared saved store.
        self.album_genre_recursive = tk.BooleanVar(
            master, value=album_genre_config.load_recursive()
        )
        # Changed in 3.3.0: Album Art Sync's scope on the ENRICH card (Q-2's
        # album-grouping item).
        # Changed in 4.1.0: W3-4 seeds the scope from the shared saved store.
        self.art_sync_recursive = tk.BooleanVar(
            master, value=album_art_sync_config.load_recursive()
        )

        # Changed in 2.5.0: the Track Splitter's gap settings (F-E4).  Its
        # module toggle comes from the registry like every other tool's.
        # Changed in 4.1.0: all seven seed from the shared saved store (W2-1).
        self.track_splitter_output_dir = tk.StringVar(
            master, value=track_splitter_config.load_output_dir()
        )
        self.track_splitter_min_silence = tk.StringVar(
            master, value=track_splitter_config.load_min_silence()
        )
        self.track_splitter_silence_db = tk.StringVar(
            master, value=track_splitter_config.load_silence_db()
        )
        self.track_splitter_min_track = tk.StringVar(
            master, value=track_splitter_config.load_min_track()
        )
        self.track_splitter_boundary = tk.StringVar(
            master, value=track_splitter_config.load_boundary()
        )
        # Changed in 3.4.0: the naming pattern the window shows and sends.
        self.track_splitter_naming = tk.StringVar(
            master, value=track_splitter_config.load_naming()
        )
        self.track_splitter_cue = tk.BooleanVar(
            master, value=track_splitter_config.load_cue()
        )

        # Changed in 2.5.0: the Audio Joiner's boundary settings (F-E5).  Its
        # module toggle comes from the registry like every other tool's.
        # Changed in 4.1.0: W4-4 seeds all five settings from the shared saved
        # store in their own helper (D3).
        self._init_audio_joiner(master)

        # ── CUE Sheet Generator controls ─────────────────────────────────────
        # Changed in 3.4.0: the sheet file and the two album fields the window
        # offers; each is optional, so the tool keeps its own defaults.
        # Changed in 4.1.0: W4-11 seeds all three settings from the shared
        # saved store in their own helper (D3).
        self._init_cue_sheet(master)

        # ── Tag Field Updater controls ───────────────────────────────────────
        # Changed in 4.1.0: W4-3 seeds all five settings from the shared saved
        # store in their own helper (D3).
        self._init_tag_field_updater(master)

        # ── Pitch / Time controls ────────────────────────────────────────────
        # The card emits one mode, never both: the tool's command refuses a
        # launch that sets both flags (F-S4).
        # Changed in 4.1.0: W4-12 seeds all three settings from the shared
        # saved store in their own helper (D3).
        self._init_pitch_time(master)

        # ── ASX Playlist Extractor controls ──────────────────────────────────
        # Changed in 4.1.0: W4-14 seeds the scope from the shared saved store,
        # so the card opens on what the window saved (D3).
        self.asx_recursive = tk.BooleanVar(master, value=asx_config.load_recursive())

        # Changed in 4.1.0: W3-7 seeds Mood Analyzer's scope from the shared
        # saved store, so the card opens on what the window saved.
        self.mood_recursive = tk.BooleanVar(master, value=mood_config.load_recursive())
        # The same choice for the other three analysis tools (REC-2).
        # Changed in 4.1.0: W3-5 seeds BPM's scope from the shared saved store.
        self.bpm_recursive = tk.BooleanVar(master, value=bpm_config.load_recursive())
        self.key_recursive = tk.BooleanVar(master, value=key_config.load_recursive())
        # Changed in 4.1.0: W3-9 seeds Tempo Analyzer's scope from the shared
        # saved store, so the card opens on what the window saved.
        self.tempo_recursive = tk.BooleanVar(
            master, value=tempo_config.load_recursive()
        )
        # Changed in 4.1.0: W3-10 seeds Genre Sync's scope from the shared
        # saved store, so the card opens on what the window saved.
        self.genre_sync_recursive = tk.BooleanVar(
            master, value=genre_sync_config.load_recursive()
        )

        # ── Restoration controls ─────────────────────────────────────────────
        # 0.98 of the file's own peak is the ceiling a clipped sample sits at;
        # 50 ms is the longest plateau the reconstruction will attempt.  The
        # de-crackle settings are the DSP's own defaults (4x the local median,
        # 2 ms wide); ``declip`` stays the default mode so an existing preset
        # runs what it always did.
        #
        # Changed in 3.0.0: the mode and de-crackle settings (F-M4 order #6).
        # Changed in 4.1.0: W4-1 seeds all nine settings from the shared saved
        # store, so the card opens on what the window saved.
        self.restore_mode = tk.StringVar(master, value=restoration_config.load_mode())
        self.restore_stages = tk.StringVar(
            master, value=restoration_config.load_stages()
        )
        self.restore_threshold = tk.StringVar(
            master, value=restoration_config.load_threshold()
        )
        self.restore_max_run = tk.StringVar(
            master, value=restoration_config.load_max_run()
        )
        self.restore_crackle_ratio = tk.StringVar(
            master, value=restoration_config.load_crackle_ratio()
        )
        self.restore_crackle_max_ms = tk.StringVar(
            master, value=restoration_config.load_crackle_max_ms()
        )
        self.restore_wow_drift = tk.StringVar(
            master, value=restoration_config.load_wow_drift()
        )
        # Changed in 3.0.0: the de-reverb's reverb time (F-M4 order #8).
        self.restore_dereverb_rt60 = tk.StringVar(
            master, value=restoration_config.load_dereverb_rt60()
        )

        # Changed in 2.5.0: the channel utility's rule and parameters (F-E6).
        # The values are the shared operation ids, so the card cannot offer a
        # rule the CLI would refuse.
        self.channel_tools_operation = tk.StringVar(
            master, value=channel_tools_config.load_operation()
        )
        self.channel_tools_width = tk.StringVar(
            master, value=channel_tools_config.load_width()
        )
        self.channel_tools_source_channel = tk.StringVar(
            master, value=channel_tools_config.load_source_channel()
        )
        self.channel_tools_invert = tk.StringVar(
            master, value=channel_tools_config.load_invert_target()
        )

    # ── Backward-compatible property aliases for utility toggles ──────────────
    # These delegate to the module_toggles dict so existing card code and
    # tests continue to work unchanged.  New code should use
    # state.module_toggles["converter"] directly.

    @property
    def converter_toggle(self) -> tk.BooleanVar:
        """Return ``module_toggles['converter']`` (legacy alias)."""
        return self.module_toggles["converter"]

    @converter_toggle.setter
    def converter_toggle(self, value: tk.BooleanVar) -> None:
        self.module_toggles["converter"] = value

    @property
    def asx_extractor_toggle(self) -> tk.BooleanVar:
        """Return ``module_toggles['asx_extractor']`` (legacy alias)."""
        return self.module_toggles["asx_extractor"]

    @asx_extractor_toggle.setter
    def asx_extractor_toggle(self, value: tk.BooleanVar) -> None:
        self.module_toggles["asx_extractor"] = value

    @property
    def cd_ripper_toggle(self) -> tk.BooleanVar:
        """Return ``module_toggles['cd_ripper']`` (legacy alias)."""
        return self.module_toggles["cd_ripper"]

    @cd_ripper_toggle.setter
    def cd_ripper_toggle(self, value: tk.BooleanVar) -> None:
        self.module_toggles["cd_ripper"] = value

    @property
    def library_stats_toggle(self) -> tk.BooleanVar:
        """Return ``module_toggles['library_stats']`` (legacy alias)."""
        return self.module_toggles["library_stats"]

    @library_stats_toggle.setter
    def library_stats_toggle(self, value: tk.BooleanVar) -> None:
        self.module_toggles["library_stats"] = value

    @property
    def track_splitter_toggle(self) -> tk.BooleanVar:
        """Return ``module_toggles['track_splitter']`` (legacy alias).

        Changed in 2.5.0: the Track Splitter's card reads it by name (F-E4).
        """
        return self.module_toggles["track_splitter"]

    @track_splitter_toggle.setter
    def track_splitter_toggle(self, value: tk.BooleanVar) -> None:
        self.module_toggles["track_splitter"] = value
