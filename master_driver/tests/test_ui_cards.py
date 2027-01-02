# Changed in 4.1.0: W4-14 ASX Playlist Extractor card uses the shared scope
# spec, canonical Guide link and idempotent preference trace.
# Changed in 4.1.0: W4-4 Audio Joiner card uses the shared segment-list editor,
# shared row builders and idempotent preference traces.
# Changed in 4.1.0: W4-3 Tag Field Updater card uses the shared rows, management
# buttons and idempotent preference traces.
# Changed in 4.1.0: W4-1 Restoration card uses the shared specs, ordered stage
# editor, card note and idempotent preference traces.
# Changed in 4.1.0: W3-10 Genre Sync card uses the shared scope spec, row
# builder and idempotent preference trace.
# Changed in 4.1.0: W3-9 Tempo Analyzer card uses the shared parameter specs,
# row builders and idempotent preference traces.
# Changed in 4.1.0: W3-8 Lyrics Manager card canonical labels, provider
# combobox, shared sliders and idempotent preference traces.
# Changed in 4.1.0: W3-7 Mood Analyzer card canonical labels, shared sliders and
# idempotent preference traces.
# Changed in 4.1.0: W3-6 Key Detector card canonical labels, shared sliders and
# idempotent preference traces.
# Changed in 4.1.0: W3-5 BPM Analyzer card canonical range label, shared
# workers slider, removed ProcessPoolExecutor caption and idempotent traces.
# Changed in 4.1.0: W2-5 Music Format Converter card canonical labels, one-row
# encoding, warning and overwrite note.
# Changed in 4.1.0: W2-3 CD Ripper card labels, choices, notes and shared values.
# Changed in 4.1.0: W2-4 Album Art Normalizer card stops and shared values.
# Changed in 4.1.0: W2-2 File Reorganizer card labels, choices, multiline boxes.
# Changed in 4.1.0: W2-1 Track Splitter card labels, caption and Browse title.
# Changed in 3.8.0: Tag Field Updater rule template combo (WP-8).
# Changed in 3.8.0: CD Ripper card dependency order and dependent-control locks.
# Changed in 3.2.0: Channel Tools and Restoration sub-folder switches.
# Changed in 3.2.0: the Lyrics Manager card's sub-folder switch (REC-2).
# Changed in 3.2.0: the Album Art Normalizer card's sub-folder switch (REC-2).
"""
Tests for master_driver.ui.cards.*

Changed in 4.1.0: W4-12 aligns the Pitch / Time card radio wording with the
window (Tempo and Pitch) and keeps both sliders in the same order.
Changed in 4.1.0: TestTagEditorCard locks the no-batch-settings note and the
empty parameter body (W4-13).

Changed in 3.2.0: the Mood Analyzer card's *Include subfolders* switch (REC-2).
Changed in 3.2.0: the Channel Tools card builds its sub-folder switch inside
its frame, locked by ``test_the_switch_is_built_inside_the_card``.

Strategy
--------
All tkinter widgets are constructed against a real (but hidden) Tk root so
that pack/grid geometry calls and variable bindings execute without error.
A single ``root`` fixture creates the root once for the whole session; each
test gets a fresh ``tk.Frame`` parent so widgets from different tests cannot
interfere.

What is verified for each card
--------------------------------
1.  ``build()`` completes without raising any exception.
2.  The header Checkbutton/Radiobutton is wired to the correct state variable.
3.  The expand/collapse button toggles the body frame in and out.
4.  Parameter Entry / Combobox widgets are wired to the correct state variable.
5.  Edge-case: ``build()`` is idempotent — calling it twice on separate parents
    does not raise.

Because cards are pure UI composition (no business logic), these tests focus
on *construction correctness and widget-variable binding*, not on visual
appearance.

Changed in 1.0.1: updates the Library Statistics card fixture.

Changed in 1.1.0: adds the Audio Enhancer card's preset-vocabulary lock (every
shared ``PresetName`` member, Custom included, must be selectable there).

Changed in 1.2.0: supplies the new fingerprinter card variables.

Changed in 2.1.0: adds the Stem Separator card's variables to the shared state
stub, and locks its new Browse button: the chosen folder reaches the state
variable, a re-browse starts from the current value only when it is a real
folder, and a cancelled dialog leaves the entry alone.

Changed in 2.3.1: locks the effective text contrast of the BPM Analyzer and
Lyrics Manager cards in all four theme states, so a themed background with no
foreground cannot ship again (PLAN_restoration_2026-10-31.md T-01).

Changed in 3.3.0: every card's *Include subfolders* switch must be the body's
first line, every numeric setting must be a slider bound to its state variable
with its value above the track and its range beside it, every numeric drop-down
must be a slider over the same stops, every output-directory field must offer a
Browse button, and so must every optional export file.  The
``TestCardLayoutContract`` classes hold all five rules in one place.

Changed in 3.4.0: the card fixtures carry the controls the audit found missing
— the CUE sheet fields, the Track Splitter naming pattern, the Spectrum Viewer
colour map, the Spectral Repair selection, the Library Statistics Camelot tick
and the Tag Field Updater filename source.
Changed in 3.5.1: each card carries one Guide link to its guide section
(Phase 6).
Changed in 3.6.0: the Waveform Editor card joins the card locks (WP-1).

Changed in 3.7.0: the shared stem-separator state stub carries the guitar,
piano, two-stem, format, bit-depth and sample-rate controls (WP-6), and
TestStemSeparatorCard locks the Model and Device rows above Stems (D42).
Changed in 3.7.0: TestDependencyOrderCards locks each reordered Master Driver
card so a field another field depends on stays above it (D43).
Changed in 3.8.0: TestCdRipperCard and TestDependencyOrderCards lock the CD
Ripper card's dependency order, the disabled Read Attempts state and the
Verify Rips / Test & Copy sync (D48).
Changed in 3.8.0: the ReplayGain card's Tag format combobox shows the shared
Auto, ReplayGain and R128 labels while the state keeps the lowercase CLI
values (WP-11).
Changed in 4.1.0: TestScrubberCard locks the canonical switch labels, their
order and the custom-tag window-only note (W3-1).
Changed in 4.1.0: TestReplayGainCard locks the canonical Target LUFS Level row,
its five stops and span, the Tag format row and the lossless MP3 gain switch
(W3-2).
Changed in 4.1.0: TestAlbumGenreCard locks the canonical Minimum Coverage (%):
label shared with the window (W3-3).
"""

import json
import sys
import tkinter as tk
from collections.abc import Iterator
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import pytest

from audio_suite_shared import styles
from library_stats.core import parameters as library_stats_parameters
from master_driver.state.app_state import AppState
from tests.tk_cleanup import destroy_tk_tree
from track_splitter.core.models import DEFAULT_NAMING

# ---------------------------------------------------------------------------
# Headless Tk setup
# ---------------------------------------------------------------------------
# The `root` fixture (session-scoped, real hidden Tk()) is provided by
# conftest.py and shared across all test files in this directory.


@pytest.fixture()
def parent(root):
    """Fresh Frame parent for each test so geometry state is isolated.

    Changed in 3.4.0: the frame is freed with ``destroy_tk_tree``, which cancels
    the ``after`` timers the widgets inside it scheduled.  The root conftest now
    fails a test that leaves a timer armed, so a plain ``destroy`` - which Tk
    does not cancel timers for - is the leak that lock reports.
    """
    frame = tk.Frame(root)
    yield frame
    destroy_tk_tree(frame)


# ---------------------------------------------------------------------------
# AppState stub — real tk variables, no audio_suite_shared dependency
# ---------------------------------------------------------------------------


def _make_state(root_widget):
    """Build a minimal AppState-like namespace with real tk variables."""
    state = MagicMock()

    # Core tk variables (real, so pack/trace calls work)
    state.module_toggles = {
        key: tk.BooleanVar(root_widget, value=False)
        for key in (
            "scrubber",
            "album_genre",
            "genre_sync",
            "replaygain",
            "bpm",
            "tempo",
            "key",
            "mood_analyzer",
            "art",
            "lyrics_manager",
            "converter",
            "asx_extractor",
            "cd_ripper",
            "library_stats",
            "tag_field_updater",
            "tag_editor",
            "fingerprinter",
            "file_reorganizer",
            "album_art_normalizer",
            "stem_separator",
            "restoration",
            "artwork",
            "duplicate_finder",
            "spectral_viewer",
            "spectral_repair",
            "audio_joiner",
            "pitch_time",
            "track_splitter",
            "channel_tools",
            "cue_sheet",
            # Changed in 3.6.0: the Waveform Editor card (WP-1).
            "waveform_editor",
        )
    }

    state.stem_separator_output_dir = tk.StringVar(root_widget, value="")
    state.stem_separator_model = tk.StringVar(root_widget, value="htdemucs")
    state.stem_separator_device = tk.StringVar(root_widget, value="auto")
    state.stem_separator_device_status = tk.StringVar(root_widget, value="")
    state.stem_separator_mix = tk.BooleanVar(root_widget, value=False)
    state.stem_separator_vocals = tk.BooleanVar(root_widget, value=True)
    state.stem_separator_drums = tk.BooleanVar(root_widget, value=True)
    state.stem_separator_bass = tk.BooleanVar(root_widget, value=True)
    state.stem_separator_other = tk.BooleanVar(root_widget, value=True)
    # Changed in 3.7.0: the six-stem, two-stem and output-option controls.
    state.stem_separator_guitar = tk.BooleanVar(root_widget, value=True)
    state.stem_separator_piano = tk.BooleanVar(root_widget, value=True)
    state.stem_separator_two_stem = tk.BooleanVar(root_widget, value=False)
    state.stem_separator_format = tk.StringVar(root_widget, value="wav")
    state.stem_separator_bit_depth = tk.StringVar(root_widget, value="16")
    state.stem_separator_sample_rate = tk.StringVar(root_widget, value="model")

    state.scrubber_preserve_lyrics = tk.BooleanVar(root_widget, value=True)
    state.scrubber_preserve_album_artist = tk.BooleanVar(root_widget, value=True)
    state.scrubber_preserve_embedded_art = tk.BooleanVar(root_widget, value=True)
    state.scrubber_recursive = tk.BooleanVar(root_widget)
    state.album_genre_coverage = tk.StringVar(root_widget, value="50")
    state.album_genre_recursive = tk.BooleanVar(root_widget)
    state.rg_lufs = tk.StringVar(root_widget, value="-16.0")
    state.rg_recursive = tk.BooleanVar(root_widget)
    state.rg_tag_mode = tk.StringVar(root_widget, value="auto")
    state.rg_apply_gain = tk.BooleanVar(root_widget)
    state.bpm_range_min = tk.StringVar(root_widget, value="75")
    state.bpm_range_max = tk.StringVar(root_widget, value="175")
    state.bpm_duration = tk.StringVar(root_widget, value="90")
    state.tempo_scheme = tk.StringVar(root_widget, value="Italian")
    state.key_duration = tk.StringVar(root_widget, value="90")
    state.key_parallel = tk.BooleanVar(root_widget, value=False)
    state.key_workers = tk.StringVar(root_widget, value="4")
    state.mood_duration = tk.StringVar(root_widget, value="90")
    state.mood_parallel = tk.BooleanVar(root_widget, value=False)
    state.mood_workers = tk.StringVar(root_widget, value="4")
    state.mood_recursive = tk.BooleanVar(root_widget)
    state.bpm_recursive = tk.BooleanVar(root_widget)
    state.key_recursive = tk.BooleanVar(root_widget)
    state.tempo_recursive = tk.BooleanVar(root_widget)
    state.genre_sync_recursive = tk.BooleanVar(root_widget)
    state.stem_recursive = tk.BooleanVar(root_widget)
    state.art_normalizer_size = tk.StringVar(root_widget, value="800")
    state.art_normalizer_recursive = tk.BooleanVar(root_widget)
    state.art_res = tk.StringVar(root_widget, value="800")
    state.art_purge = tk.BooleanVar(root_widget, value=True)
    from audio_suite_shared.constants import DEFAULT_RECURSIVE_SCAN

    state.art_sync_recursive = tk.BooleanVar(root_widget, value=DEFAULT_RECURSIVE_SCAN)
    state.lyrics_provider = tk.StringVar(root_widget, value="lrclib")
    state.lyrics_request_timeout = tk.StringVar(root_widget, value="10")
    state.lyrics_skip_existing = tk.BooleanVar(root_widget, value=True)
    state.lyrics_plain_fallback = tk.BooleanVar(root_widget, value=True)
    state.lyrics_parallel = tk.BooleanVar(root_widget, value=False)
    state.lyrics_workers = tk.StringVar(root_widget, value="4")
    state.lyrics_recursive = tk.BooleanVar(root_widget)
    state.restoration_recursive = tk.BooleanVar(root_widget)

    state.converter_toggle = tk.BooleanVar(root_widget, value=False)
    state.converter_output_format = tk.StringVar(root_widget, value="mp3")
    state.converter_quality = tk.StringVar(root_widget, value="highest")
    state.converter_bit_depth = tk.StringVar(root_widget, value="auto")
    state.converter_delete_originals = tk.BooleanVar(root_widget, value=False)
    state.converter_output_dir = tk.StringVar(root_widget, value="")
    state.converter_sample_rate = tk.StringVar(root_widget, value="source")
    state.converter_normalize_mp3 = tk.BooleanVar(root_widget, value=False)
    state.converter_dither = tk.BooleanVar(root_widget, value=True)
    state.converter_bitrate_kbps = tk.StringVar(root_widget, value="")
    state.converter_rate_mode = tk.StringVar(root_widget, value="auto")
    state.converter_resampler = tk.StringVar(root_widget, value="soxr")
    state.converter_copy_stream = tk.BooleanVar(root_widget, value=False)
    state.converter_overwrite = tk.StringVar(root_widget, value="replace")
    state.converter_target_lufs = tk.StringVar(root_widget, value="-16.0")

    state.asx_extractor_toggle = tk.BooleanVar(root_widget, value=False)
    state.asx_recursive = tk.BooleanVar(root_widget)
    state.cd_ripper_toggle = tk.BooleanVar(root_widget, value=False)
    state.cd_ripper_output_dir = tk.StringVar(root_widget, value="")
    state.cd_ripper_format = tk.StringVar(root_widget, value="flac")
    state.cd_ripper_tracks = tk.StringVar(root_widget, value="")
    state.cd_ripper_cue = tk.BooleanVar(root_widget, value=False)

    state.fingerprinter_lookup = tk.BooleanVar(root_widget, value=True)
    state.fingerprinter_write_tags = tk.BooleanVar(root_widget, value=False)
    state.fingerprinter_write_mbids = tk.BooleanVar(root_widget, value=False)
    state.fingerprinter_mbid_region = tk.StringVar(root_widget, value="")
    state.fingerprinter_musicbrainz = tk.BooleanVar(root_widget, value=False)
    state.fingerprinter_write_isrc = tk.BooleanVar(root_widget, value=False)
    state.fingerprinter_recursive = tk.BooleanVar(root_widget)
    state.fingerprinter_threshold = tk.StringVar(root_widget, value="0.5")
    state.fingerprinter_max_length = tk.StringVar(root_widget, value="120")
    state.fingerprinter_fpcalc = tk.StringVar(root_widget, value="")
    state.fingerprinter_api_key = tk.StringVar(root_widget, value="")
    state.fingerprinter_api_key_status = tk.StringVar(root_widget, value="")
    state.fingerprinter_submit_isrc = tk.BooleanVar(root_widget, value=False)
    state.fingerprinter_mb_token = tk.StringVar(root_widget, value="")
    state.fingerprinter_mb_token_status = tk.StringVar(root_widget, value="")
    state.fingerprinter_album_mode = tk.BooleanVar(root_widget, value=False)

    state.library_stats_toggle = tk.BooleanVar(root_widget, value=False)
    state.library_stats_incremental = tk.StringVar(
        root_widget, value=library_stats_parameters.SCAN_MODE.default
    )
    state.library_stats_camelot = tk.BooleanVar(root_widget, value=False)
    state.library_stats_export_csv = tk.StringVar(root_widget, value="")
    state.library_stats_export_json = tk.StringVar(root_widget, value="")
    state.library_stats_export_m3u = tk.StringVar(root_widget, value="")
    state.library_stats_export_html = tk.StringVar(root_widget, value="")
    state.library_stats_export_rekordbox = tk.StringVar(root_widget, value="")

    state.file_reorg_output_dir = tk.StringVar(root_widget, value="")
    state.file_reorg_action = tk.StringVar(root_widget, value="move")
    state.file_reorg_specific_pattern = tk.StringVar(root_widget, value="")
    state.file_reorg_various_pattern = tk.StringVar(root_widget, value="")

    _add_card_state(state, root_widget)

    return state


def _add_card_state(state, root_widget) -> None:
    """The rest of the card variables, kept out of ``_make_state``'s budget.

    Numeric and folder settings, the appearance variables the SETTINGS cards
    read, and the converter's format lists all live here.
    """
    state.bpm_parallel = tk.BooleanVar(root_widget, value=False)
    state.bpm_workers = tk.StringVar(root_widget, value="4")
    state.converter_target_lufs = tk.StringVar(root_widget, value="-16.0")
    state.art_min_dim = tk.StringVar(root_widget, value="500")
    state.art_match_threshold = tk.StringVar(root_widget, value="0.85")

    state.artwork_sidecar_name = tk.StringVar(root_widget, value="cover")
    state.artwork_force = tk.BooleanVar(root_widget, value=False)
    state.artwork_recursive = tk.BooleanVar(root_widget)

    state.restore_mode = tk.StringVar(root_widget, value="declip")
    state.restore_stages = tk.StringVar(root_widget, value="")
    state.restore_threshold = tk.StringVar(root_widget, value="0.98")
    state.restore_max_run = tk.StringVar(root_widget, value="50")
    state.restore_crackle_ratio = tk.StringVar(root_widget, value="4.0")
    state.restore_crackle_max_ms = tk.StringVar(root_widget, value="2.0")
    state.restore_wow_drift = tk.StringVar(root_widget, value="3.0")
    state.restore_dereverb_rt60 = tk.StringVar(root_widget, value="0.6")

    state.spectral_output_dir = tk.StringVar(root_widget, value="")
    state.spectral_n_fft = tk.StringVar(root_widget, value="2048")
    state.spectral_db_range = tk.StringVar(root_widget, value="80")
    state.spectral_cmap = tk.StringVar(root_widget, value="magma")
    state.spectral_start_s = tk.StringVar(root_widget, value="0")
    state.spectral_end_s = tk.StringVar(root_widget, value="0")
    state.spectral_max_freq = tk.StringVar(root_widget, value="0")
    state.spectral_repair_op = tk.StringVar(root_widget, value="attenuate")
    state.spectral_repair_band = tk.StringVar(root_widget, value="50-60")
    state.spectral_repair_db = tk.StringVar(root_widget, value="-12")
    state.spectral_repair_start = tk.StringVar(root_widget, value="0")
    state.spectral_repair_end = tk.StringVar(root_widget, value="0")
    state.spectral_repair_method = tk.StringVar(root_widget, value="interpolate")
    state.spectral_repair_n_fft = tk.StringVar(root_widget, value="2048")

    state.cd_ripper_output_dir = tk.StringVar(root_widget, value="")
    state.cd_ripper_format = tk.StringVar(root_widget, value="flac")
    state.cd_ripper_quality = tk.StringVar(root_widget, value="")
    state.cd_ripper_verify = tk.StringVar(root_widget, value="twice")
    state.cd_ripper_read_mode = tk.StringVar(root_widget, value="secure")
    state.cd_ripper_read_attempts = tk.StringVar(root_widget, value="4")
    state.cd_ripper_test_and_copy = tk.BooleanVar(root_widget, value=False)
    state.cd_ripper_tracks = tk.StringVar(root_widget, value="")
    state.cd_ripper_cue = tk.BooleanVar(root_widget, value=False)

    state.duplicate_threshold = tk.StringVar(root_widget, value="0.10")
    state.duplicate_quarantine_dir = tk.StringVar(root_widget, value="")
    state.duplicate_disposition = tk.StringVar(root_widget, value="quarantine")
    state.duplicate_exact_mode = tk.StringVar(root_widget, value="off")

    state.track_splitter_min_silence = tk.StringVar(root_widget, value="700")
    state.track_splitter_silence_db = tk.StringVar(root_widget, value="-45")
    state.track_splitter_min_track = tk.StringVar(root_widget, value="5000")
    state.track_splitter_boundary = tk.StringVar(root_widget, value="midpoint")
    state.track_splitter_naming = tk.StringVar(root_widget, value=DEFAULT_NAMING)
    state.track_splitter_output_dir = tk.StringVar(root_widget, value="")
    state.track_splitter_cue = tk.BooleanVar(root_widget, value=True)

    state.cue_sheet_output = tk.StringVar(root_widget, value="")
    state.cue_sheet_album_title = tk.StringVar(root_widget, value="")
    state.cue_sheet_album_artist = tk.StringVar(root_widget, value="")

    state.tag_field_updater_filename_mode = tk.BooleanVar(root_widget, value=False)
    state.tag_field_updater_patterns = tk.StringVar(
        root_widget, value="%artist% - %title%"
    )
    state.tag_field_updater_action_group = tk.StringVar(root_widget, value="")
    state.tag_field_updater_only_fill_blanks = tk.BooleanVar(root_widget, value=True)
    state.tag_field_updater_rule_template = tk.StringVar(root_widget, value="")

    state.audio_joiner_order = tk.StringVar(root_widget, value="")
    state.audio_joiner_output = tk.StringVar(root_widget, value="")
    state.audio_joiner_gap_ms = tk.StringVar(root_widget, value="0")
    state.audio_joiner_crossfade_ms = tk.StringVar(root_widget, value="0")
    state.audio_joiner_copy = tk.BooleanVar(root_widget, value=True)

    state.pitch_time_mode = tk.StringVar(root_widget, value="tempo")
    state.pitch_time_rate = tk.StringVar(root_widget, value="1.0")
    state.pitch_time_semitones = tk.StringVar(root_widget, value="0.0")

    state.channel_tools_operation = tk.StringVar(root_widget, value="mono_mean")
    state.channel_tools_width = tk.StringVar(root_widget, value="100")
    state.channel_tools_source_channel = tk.StringVar(root_widget, value="left")
    state.channel_tools_invert = tk.StringVar(root_widget, value="both")
    state.channel_tools_recursive = tk.BooleanVar(root_widget)

    # Changed in 3.6.0: the Waveform Editor card's controls (WP-1).
    state.waveform_edits = tk.StringVar(root_widget, value="")
    state.waveform_output_dir = tk.StringVar(root_widget, value="")
    state.waveform_format = tk.StringVar(root_widget, value="auto")
    state.waveform_in_place = tk.BooleanVar(root_widget, value=False)

    state.palette_var = tk.StringVar(root_widget, value="Purple")
    state.theme_mode_var = tk.StringVar(root_widget, value="Light")
    state.font_family_var = tk.StringVar(root_widget, value="Arial")
    state.font_sizes_vars = {
        key: tk.IntVar(root_widget, value=default)
        for key, default in [
            ("Header", 16),
            ("Title_L", 22),
            ("Title", 14),
            ("Button", 11),
            ("Label", 10),
            ("Body", 9),
            ("Caption", 8),
            ("Micro", 7),
            ("Mono", 9),
        ]
    }

    # Format lists used by converter_card
    state.converter_lossy_formats = ["mp3", "aac", "m4a", "ogg", "opus", "wma"]
    state.converter_lossless_formats = ["flac", "wav", "alac", "ape", "wv"]
    state.converter_all_formats = (
        state.converter_lossy_formats + state.converter_lossless_formats
    )
    state.converter_available_formats = list(state.converter_all_formats)

    return state


# ---------------------------------------------------------------------------
# Lazy-import helpers so module-level imports don't fail when cards import
# audio_suite_shared.styles (mocked below).
# ---------------------------------------------------------------------------


def _import_card(module_path: str):
    import importlib

    return importlib.import_module(module_path)


# ---------------------------------------------------------------------------
# audio_suite_shared.styles stub so cards can be imported without the package
# ---------------------------------------------------------------------------


def _patch_styles():
    """
    Ensure audio_suite_shared.styles is importable.

    Tries the real package first. Only installs a stub if the real
    audio_suite_shared is genuinely unavailable (e.g. an isolated CI
    sandbox without the editable install) -- never overwrites a real,
    already-importable audio_suite_shared with a MagicMock.
    """
    try:
        import audio_suite_shared.styles  # noqa: F401

        return
    except ImportError:
        pass

    if "audio_suite_shared.styles" in sys.modules:
        return

    styles = MagicMock()
    styles.BG_LIGHT = "#f0f0f0"
    styles.BG_WHITE = "#ffffff"
    styles.BG_APP = "#e8e8e8"
    styles.FG_MAIN = "#000000"
    styles.FG_SUB = "#888888"
    styles.AMBER = "#f59e0b"
    styles.FONT_BODY = ("Arial", 9)
    styles.FONT_BODY_B = ("Arial", 9, "bold")
    styles.FONT_CAPTION = ("Arial", 8)
    styles.FONT_LABEL = ("Arial", 10)
    styles.FONT_LABEL_B = ("Arial", 10, "bold")
    styles.FONT_TITLE = ("Arial", 14, "bold")
    styles.FONT_MONO = ("Courier New", 9)
    styles.FONT_BUTTON = ("Arial", 11)
    styles.COLOR_ERROR = "#dc2626"
    styles.COLOR_SUCCESS = "#16a34a"
    styles.get_main = lambda: "#7c3aed"
    styles.get_dark = lambda: "#5b21b6"
    styles.PALETTES = {
        "Purple": {
            "main": "#7c3aed",
            "dark": "#5b21b6",
            "bg_light": "#ede9fe",
            "bg_white": "#ffffff",
        },
        "Blue": {
            "main": "#2563eb",
            "dark": "#1d4ed8",
            "bg_light": "#dbeafe",
            "bg_white": "#ffffff",
        },
    }
    shared_pkg = MagicMock()
    shared_pkg.styles = styles
    shared_pkg.exceptions = MagicMock()
    shared_pkg.suite_config = MagicMock()
    sys.modules["audio_suite_shared"] = shared_pkg
    sys.modules["audio_suite_shared.styles"] = styles
    sys.modules["audio_suite_shared.exceptions"] = MagicMock()
    sys.modules["audio_suite_shared.suite_config"] = MagicMock()


_patch_styles()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _find_checkbuttons(widget) -> list:
    """Recursively collect all Checkbutton widgets."""
    result = []
    if isinstance(widget, tk.Checkbutton):
        result.append(widget)
    for child in widget.winfo_children():
        result.extend(_find_checkbuttons(child))
    return result


def _find_entries(widget) -> list:
    result = []
    if isinstance(widget, tk.Entry):
        result.append(widget)
    for child in widget.winfo_children():
        result.extend(_find_entries(child))
    return result


def _find_buttons_with_textvariable(widget) -> list:
    """Find buttons that use textvariable (expand toggles)."""
    result = []
    if isinstance(widget, tk.Button):
        try:
            if widget.cget("textvariable"):
                result.append(widget)
        except tk.TclError:
            pass
    for child in widget.winfo_children():
        result.extend(_find_buttons_with_textvariable(child))
    return result


def _find_labels(widget) -> list:
    """Recursively collect all Label widgets."""
    result = []
    if isinstance(widget, tk.Label):
        result.append(widget)
    for child in widget.winfo_children():
        result.extend(_find_labels(child))
    return result


def _find_widgets_by_class(widget, cls) -> list:
    """Recursively collect widgets of a given class (e.g., tk.Scale)."""
    result = []
    if isinstance(widget, cls):
        result.append(widget)
    for child in widget.winfo_children():
        result.extend(_find_widgets_by_class(child, cls))
    return result


def _scale_variables(widget) -> list[str]:
    """The state-variable names every ``Scale`` under *widget* is bound to."""
    return [
        str(scale.cget("variable"))
        for scale in _find_widgets_by_class(widget, tk.Scale)
    ]


def _slider_value_variables(widget) -> list[str]:
    """Variables printed above a slider track.

    A choice slider moves over indices, so the user's variable is the label
    above the track rather than the Scale's own ``variable``.  Naming it here
    lets the layout contract recognise both slider kinds.
    """
    found: list[str] = []
    for block in _find_widgets_by_class(widget, tk.Frame):
        children = block.winfo_children()
        if len(children) < 2 or not isinstance(children[1], tk.Frame):
            continue
        track = children[1]
        if not any(isinstance(child, tk.Scale) for child in track.winfo_children()):
            continue
        try:
            found.append(str(children[0].cget("textvariable")))
        except tk.TclError:
            continue
        # Changed in 4.1.0: a bound choice slider shows a label variable while
        # writing its stored-id variable, so that variable is named too.
        for child in track.winfo_children():
            if isinstance(child, tk.Scale):
                bound = getattr(child, "_bound_stored_variable", None)
                if bound is not None:
                    found.append(str(bound))
    return found


def _entry_variables(widget) -> list[str]:
    """The state-variable names every ``Entry`` under *widget* is bound to."""
    return [str(entry.cget("textvariable")) for entry in _find_entries(widget)]


# ---------------------------------------------------------------------------
# album_genre_card
# ---------------------------------------------------------------------------


class TestAlbumGenreCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import album_genre_card

        return album_genre_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_album_genre_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        toggle_name = str(state.module_toggles["album_genre"])
        assert any(toggle_name in v for v in variables)

    def test_switch_uses_album_genre_recursive(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        variables = [str(b.cget("variable")) for b in _find_checkbuttons(parent)]
        assert any(str(state.album_genre_recursive) in v for v in variables)

    def test_coverage_slider_wired_to_state(self, parent, root, _import):
        """Changed in 3.3.0: the coverage is a slider, not a typed field."""
        state = _make_state(root)
        _import.build(parent, state)
        assert any(
            str(state.album_genre_coverage) in v for v in _scale_variables(parent)
        )

    def test_coverage_label_uses_canonical_window_wording(self, parent, root, _import):
        from album_genre_tagger.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        texts = [str(label.cget("text")) for label in _find_labels(parent)]
        assert parameters.MIN_COVERAGE.label in texts
        assert "Min. Coverage %:" not in texts

    def test_expand_button_present(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        assert len(_find_buttons_with_textvariable(parent)) >= 1

    def test_build_idempotent(self, root, _import):
        state = _make_state(root)
        p1 = tk.Frame(root)
        p2 = tk.Frame(root)
        _import.build(p1, state)
        _import.build(p2, state)
        p1.destroy()
        p2.destroy()


# ---------------------------------------------------------------------------
# replaygain_card
# ---------------------------------------------------------------------------


class TestReplayGainCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import replaygain_card

        return replaygain_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_replaygain_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        toggle_name = str(state.module_toggles["replaygain"])
        assert any(toggle_name in v for v in variables)

    def test_expand_button_present(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        assert len(_find_buttons_with_textvariable(parent)) >= 1

    def test_slider_and_readout_present(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        scale = next(
            widget
            for widget in _find_widgets_by_class(parent, tk.Scale)
            if getattr(widget, "_bound_stored_variable", None) is state.rg_lufs
        )
        block = scale.master.master
        value_label = block.winfo_children()[0]
        assert isinstance(value_label, tk.Label)
        shown = value_label.cget("textvariable")
        assert state.rg_lufs.get() == "-16.0"
        assert str(parent.getvar(str(shown))) == "-16.0"

    def test_slider_movement_updates_rg_lufs(self, parent, root, _import):
        """Moving the Scale slider updates state.rg_lufs via the shared stops."""
        state = _make_state(root)
        _import.build(parent, state)
        scale = next(
            widget
            for widget in _find_widgets_by_class(parent, tk.Scale)
            if getattr(widget, "_bound_stored_variable", None) is state.rg_lufs
        )
        block = scale.master.master
        shown = block.winfo_children()[0].cget("textvariable")
        scale.tk.call(scale.cget("command"), "4")
        assert state.rg_lufs.get() == "-23.0"
        assert str(parent.getvar(str(shown))) == "-23.0"
        scale.tk.call(scale.cget("command"), "0")
        assert state.rg_lufs.get() == "-12.0"
        state.rg_lufs.set("-14.0")
        assert str(parent.getvar(str(shown))) == "-14.0"

    def test_controls_use_the_window_labels_and_stops(self, parent, root, _import):
        from replaygain_analyzer.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        labels = [str(label.cget("text")) for label in _find_labels(parent)]
        assert "Target LUFS Level:" in labels
        assert "Reference LUFS:" not in labels
        assert "Tag format:" in labels
        assert parameters.TARGET_LUFS_RANGE_TEXT in labels
        scale = next(
            widget
            for widget in _find_widgets_by_class(parent, tk.Scale)
            if getattr(widget, "_bound_stored_variable", None) is state.rg_lufs
        )
        assert tuple(float(scale.cget(key)) for key in ("from", "to")) == (0.0, 4.0)
        assert float(scale.cget("resolution")) == 1.0

    def test_lossless_gain_switch_bound(self, parent, root, _import):
        from replaygain_analyzer.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        buttons = [
            button
            for button in _find_checkbuttons(parent)
            if str(button.cget("text")) == parameters.APPLY_GAIN.label
        ]
        assert len(buttons) == 1
        assert str(buttons[0].cget("variable")) == str(state.rg_apply_gain)
        buttons[0].invoke()
        assert state.rg_apply_gain.get() is True
        buttons[0].invoke()
        assert state.rg_apply_gain.get() is False

    def test_rebuilding_card_does_not_stack_preference_traces(
        self, parent, root, _import, monkeypatch
    ):
        from replaygain_analyzer.utils import config as replaygain_config

        state = _make_state(root)
        save = MagicMock()
        monkeypatch.setitem(replaygain_config.PREFERENCE_SAVERS, "target_lufs", save)
        _import.build(parent, state)
        second = tk.Frame(root)
        try:
            _import.build(second, state)
            state.rg_lufs.set("-23.0")
        finally:
            destroy_tk_tree(second)

        save.assert_called_once_with("-23.0")

    def test_include_subfolders_checkbutton_bound(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        assert any(
            "Include subfolders" == str(b.cget("text"))
            and str(state.rg_recursive) == str(b.cget("variable"))
            for b in btns
        )

    def test_tag_format_combobox_bound(self, parent, root, _import):
        from tkinter import ttk

        state = _make_state(root)
        _import.build(parent, state)
        combos = _find_widgets_by_class(parent, ttk.Combobox)
        assert len(combos) == 1
        combo = combos[0]
        assert tuple(combo["values"]) == ("Auto", "ReplayGain", "R128")
        assert str(combo.cget("state")) == "readonly"
        assert state.rg_tag_mode.get() == "auto"
        assert combo.get() == "Auto"

        combo.set("R128")
        combo.event_generate("<<ComboboxSelected>>")
        assert state.rg_tag_mode.get() == "r128"

        state.rg_tag_mode.set("replaygain")
        root.update()
        assert combo.get() == "ReplayGain"


# ---------------------------------------------------------------------------
# bpm_card
# ---------------------------------------------------------------------------


class TestBpmCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import bpm_card

        return bpm_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_bpm_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.module_toggles["bpm"]) in v for v in variables)

    def test_min_slider_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        assert any(str(state.bpm_range_min) in v for v in _scale_variables(parent))

    def test_max_slider_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        assert any(str(state.bpm_range_max) in v for v in _scale_variables(parent))

    def test_duration_slider_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        assert any(str(state.bpm_duration) in v for v in _scale_variables(parent))

    def test_workers_slider_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        assert any(str(state.bpm_workers) in v for v in _scale_variables(parent))

    def test_the_range_thumbs_cannot_cross(self, parent, root, _import):
        """Dragging one end past the other carries it, never inverts the pair."""
        state = _make_state(root)
        _import.build(parent, state)
        state.bpm_range_min.set("180")
        state.bpm_range_max.set("175")
        low = next(
            s
            for s in _find_widgets_by_class(parent, tk.Scale)
            if str(s.cget("variable")) == str(state.bpm_range_min)
        )
        # Tk calls the scale's command with the new value after a drag; calling
        # it the same way exercises the guard the user's drag would.
        state.bpm_range_min.set("200")
        low.tk.call(str(low.cget("command")), "200")
        assert float(state.bpm_range_max.get()) >= float(state.bpm_range_min.get())

    def test_the_labels_match_the_canonical_contract(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        texts = [str(label.cget("text")) for label in _find_labels(parent)]
        assert texts.count("BPM Range (Min - Max):") == 1
        assert "BPM Range:" not in texts
        assert "Analysis Duration (s):" in texts
        assert "Workers:" in texts
        assert not any("ProcessPoolExecutor" in text for text in texts)

    def test_rebuilding_card_does_not_stack_preference_traces(
        self, parent, root, _import, monkeypatch
    ):
        from bpm_analyzer.utils import config as bpm_config

        state = _make_state(root)
        save = MagicMock()
        monkeypatch.setitem(bpm_config.PREFERENCE_SAVERS, "bpm_min", save)
        _import.build(parent, state)
        second = tk.Frame(root)
        try:
            _import.build(second, state)
            state.bpm_range_min.set("60")
        finally:
            destroy_tk_tree(second)

        save.assert_called_once_with("60")


# ---------------------------------------------------------------------------
# art_card
# ---------------------------------------------------------------------------


class TestArtCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import art_card

        return art_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_art_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.module_toggles["art"]) in v for v in variables)

    def test_purge_checkbutton_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.art_purge) in v for v in variables)

    def test_scope_checkbutton_wired_to_art_sync_recursive(self, parent, root, _import):
        """Changed in 3.3.0: the card's *Include subfolders* switch (Q-2)."""
        state = _make_state(root)
        _import.build(parent, state)
        variables = [str(b.cget("variable")) for b in _find_checkbuttons(parent)]
        assert any(str(state.art_sync_recursive) in v for v in variables)

    def test_controls_use_the_window_labels_and_order(self, parent, root, _import):
        from album_art_sync.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        labels = [str(label.cget("text")) for label in _find_labels(parent)]
        assert "Embedded Res:" in labels
        assert "Max Resolution:" not in labels
        assert "Min Image Dimension (px):" in labels
        assert "Album Match Threshold:" in labels
        button_texts = [str(btn.cget("text")) for btn in _find_checkbuttons(parent)]
        assert parameters.PURGE.label in button_texts
        assert "Purge existing artwork first" not in button_texts
        assert parameters.RECURSIVE.label in button_texts

    def test_numeric_options_are_sliders_over_the_same_stops(
        self, parent, root, _import
    ):
        """Changed in 3.3.0: the three numeric drop-downs became sliders."""
        from tkinter import ttk

        state = _make_state(root)
        _import.build(parent, state)
        scales = _find_widgets_by_class(parent, tk.Scale)
        assert len(scales) == 3
        combos = _find_widgets_by_class(parent, ttk.Combobox)
        assert combos == []

        parent.tk.call(scales[0].cget("command"), "3")
        assert state.art_res.get() == "1200"
        parent.tk.call(scales[1].cget("command"), "6")
        assert state.art_min_dim.get() == "1000"
        parent.tk.call(scales[1].cget("command"), "0")
        assert state.art_min_dim.get() == "200"
        parent.tk.call(scales[2].cget("command"), "0")
        assert state.art_match_threshold.get() == "0.50"

    def test_rebuilding_card_does_not_stack_preference_traces(
        self, parent, root, _import, monkeypatch
    ):
        from album_art_sync.utils import config as album_art_config

        state = _make_state(root)
        save = MagicMock()
        monkeypatch.setitem(album_art_config.PREFERENCE_SAVERS, "embed_size", save)
        _import.build(parent, state)
        second = tk.Frame(root)
        try:
            _import.build(second, state)
            state.art_res.set("1200")
        finally:
            destroy_tk_tree(second)

        save.assert_called_once_with("1200")


# ---------------------------------------------------------------------------
# genre_sync_card
# ---------------------------------------------------------------------------


class TestGenreSyncCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import genre_sync_card

        return genre_sync_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_genre_sync_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.module_toggles["genre_sync"]) in v for v in variables)

    def test_scope_checkbutton_wired_to_state(self, parent, root, _import):
        """The batch's Include subfolders reads the driver's own variable."""
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.genre_sync_recursive) in v for v in variables)

    def test_scope_switch_uses_the_shared_label(self, parent, root, _import):
        from genre_sync.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        switch_texts = [str(box.cget("text")) for box in _find_checkbuttons(parent)]
        assert parameters.RECURSIVE.label in switch_texts

    def test_rebuilding_card_does_not_stack_preference_traces(
        self, parent, root, _import, monkeypatch
    ):
        from genre_sync.utils import config as genre_sync_config

        state = _make_state(root)
        recursive_save = MagicMock()
        monkeypatch.setitem(
            genre_sync_config.PREFERENCE_SAVERS, "recursive", recursive_save
        )
        _import.build(parent, state)
        second = tk.Frame(root)
        try:
            _import.build(second, state)
            state.genre_sync_recursive.set(True)
        finally:
            destroy_tk_tree(second)

        recursive_save.assert_called_once_with(True)


# ---------------------------------------------------------------------------
# key_card
# ---------------------------------------------------------------------------


class TestKeyCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import key_card

        return key_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_key_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.module_toggles["key"]) in v for v in variables)

    def test_duration_slider_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        assert any(str(state.key_duration) in v for v in _scale_variables(parent))

    def test_workers_slider_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        assert any(str(state.key_workers) in v for v in _scale_variables(parent))

    def test_scope_and_parallel_checkbuttons_wired_to_state(
        self, parent, root, _import
    ):
        state = _make_state(root)
        _import.build(parent, state)
        variables = [str(b.cget("variable")) for b in _find_checkbuttons(parent)]
        assert any(str(state.key_recursive) in v for v in variables)
        assert any(str(state.key_parallel) in v for v in variables)

    def test_the_labels_and_bounds_match_the_canonical_contract(
        self, parent, root, _import
    ):
        state = _make_state(root)
        _import.build(parent, state)
        texts = [str(label.cget("text")) for label in _find_labels(parent)]
        switch_texts = [str(box.cget("text")) for box in _find_checkbuttons(parent)]
        assert "Include subfolders" in switch_texts
        assert "Parallel Processing" in switch_texts
        assert "Analysis Duration (s):" in texts
        assert "Workers:" in texts
        assert "Analysis Duration (seconds):" not in texts
        assert not any("ProcessPoolExecutor" in text for text in switch_texts)
        assert not any("ProcessPoolExecutor" in text for text in texts)
        scales = _find_widgets_by_class(parent, tk.Scale)
        by_var = {str(scale.cget("variable")): scale for scale in scales}
        duration = by_var[str(state.key_duration)]
        workers = by_var[str(state.key_workers)]
        assert (
            float(duration.cget("from")),
            float(duration.cget("to")),
            float(duration.cget("resolution")),
        ) == (10.0, 600.0, 10.0)
        assert (
            float(workers.cget("from")),
            float(workers.cget("to")),
            float(workers.cget("resolution")),
        ) == (1.0, 8.0, 1.0)

    def test_rebuilding_card_does_not_stack_preference_traces(
        self, parent, root, _import, monkeypatch
    ):
        from key_detector.utils import config as key_config

        state = _make_state(root)
        save = MagicMock()
        monkeypatch.setitem(key_config.PREFERENCE_SAVERS, "duration", save)
        _import.build(parent, state)
        second = tk.Frame(root)
        try:
            _import.build(second, state)
            state.key_duration.set("150")
        finally:
            destroy_tk_tree(second)

        save.assert_called_once_with("150")


# ---------------------------------------------------------------------------
# mood_analyzer_card
# ---------------------------------------------------------------------------


class TestMoodAnalyzerCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import mood_analyzer_card

        return mood_analyzer_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_mood_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.module_toggles["mood_analyzer"]) in v for v in variables)

    def test_duration_and_workers_are_sliders(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        var_names = _scale_variables(parent)
        assert any(str(state.mood_duration) in v for v in var_names)
        assert any(str(state.mood_workers) in v for v in var_names)

    def test_parallel_checkbutton_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.mood_parallel) in v for v in variables)

    def test_scope_and_parallel_checkbuttons_wired_to_state(
        self, parent, root, _import
    ):
        state = _make_state(root)
        _import.build(parent, state)
        variables = [str(b.cget("variable")) for b in _find_checkbuttons(parent)]
        assert any(str(state.mood_recursive) in v for v in variables)
        assert any(str(state.mood_parallel) in v for v in variables)

    def test_the_labels_and_bounds_match_the_canonical_contract(
        self, parent, root, _import
    ):
        state = _make_state(root)
        _import.build(parent, state)
        texts = [str(label.cget("text")) for label in _find_labels(parent)]
        switch_texts = [str(box.cget("text")) for box in _find_checkbuttons(parent)]
        assert "Include subfolders" in switch_texts
        assert "Parallel Processing" in switch_texts
        assert "Analysis Duration (s):" in texts
        assert "Workers:" in texts
        assert "Analysis Duration (seconds):" not in texts
        assert not any("ProcessPoolExecutor" in text for text in switch_texts)
        assert not any("ProcessPoolExecutor" in text for text in texts)
        scales = _find_widgets_by_class(parent, tk.Scale)
        by_var = {str(scale.cget("variable")): scale for scale in scales}
        duration = by_var[str(state.mood_duration)]
        workers = by_var[str(state.mood_workers)]
        assert (
            float(duration.cget("from")),
            float(duration.cget("to")),
            float(duration.cget("resolution")),
        ) == (10.0, 600.0, 10.0)
        assert (
            float(workers.cget("from")),
            float(workers.cget("to")),
            float(workers.cget("resolution")),
        ) == (1.0, 8.0, 1.0)

    def test_rebuilding_card_does_not_stack_preference_traces(
        self, parent, root, _import, monkeypatch
    ):
        from mood_analyzer.utils import config as mood_config

        state = _make_state(root)
        save = MagicMock()
        monkeypatch.setitem(mood_config.PREFERENCE_SAVERS, "duration", save)
        _import.build(parent, state)
        second = tk.Frame(root)
        try:
            _import.build(second, state)
            state.mood_duration.set("150")
        finally:
            destroy_tk_tree(second)

        save.assert_called_once_with("150")


# ---------------------------------------------------------------------------
# tempo_card
# ---------------------------------------------------------------------------


class TestTempoCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import tempo_card

        return tempo_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_tempo_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.module_toggles["tempo"]) in v for v in variables)

    def test_the_scheme_row_matches_the_shared_spec(self, parent, root, _import):
        """W3-9: the card offers the tool's schemes from the shared spec.

        Changed in 3.4.0: the card offers the tool's own schemes.
        """
        from tkinter import ttk

        from tempo_analyzer.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        combo = next(
            widget
            for widget in _find_widgets_by_class(parent, ttk.Combobox)
            if tuple(widget.cget("values")) == parameters.SCHEME.display_values()
        )
        assert str(combo.cget("state")) == "readonly"
        assert combo.get() == str(parameters.SCHEME.default)
        assert parameters.SCHEME.label in [
            str(label.cget("text")) for label in _find_labels(parent)
        ]
        combo.current(1)
        combo.event_generate("<<ComboboxSelected>>")
        root.update_idletasks()
        assert state.tempo_scheme.get() == "English"
        state.tempo_scheme.set("Dance")
        root.update_idletasks()
        assert combo.get() == "Dance"

    def test_scope_switch_uses_the_shared_label(self, parent, root, _import):
        from tempo_analyzer.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        switch_texts = [str(box.cget("text")) for box in _find_checkbuttons(parent)]
        assert parameters.RECURSIVE.label in switch_texts

    def test_rebuilding_card_does_not_stack_preference_traces(
        self, parent, root, _import, monkeypatch
    ):
        from tempo_analyzer.utils import config as tempo_config

        state = _make_state(root)
        scheme_save = MagicMock()
        recursive_save = MagicMock()
        monkeypatch.setitem(tempo_config.PREFERENCE_SAVERS, "scheme", scheme_save)
        monkeypatch.setitem(tempo_config.PREFERENCE_SAVERS, "recursive", recursive_save)
        _import.build(parent, state)
        second = tk.Frame(root)
        try:
            _import.build(second, state)
            state.tempo_scheme.set("English")
            state.tempo_recursive.set(True)
        finally:
            destroy_tk_tree(second)

        scheme_save.assert_called_once_with("English")
        recursive_save.assert_called_once_with(True)


class TestTrackSplitterCard:
    """Changed in 3.4.0: the card reads the splitter's own sets and rules."""

    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import track_splitter_card

        return track_splitter_card

    @staticmethod
    def _boundary_combo(parent, state):
        from tkinter import ttk

        return next(
            widget
            for widget in _find_widgets_by_class(parent, ttk.Combobox)
            if "Midpoint (half either side)" in str(widget.cget("values"))
        )

    def test_the_boundary_list_shows_friendly_labels_with_stored_ids(
        self, parent, root, _import
    ) -> None:
        expected = (
            "Midpoint (half either side)",
            "Cut at silence start",
            "Cut at silence end",
        )
        state = _make_state(root)
        _import.build(parent, state)
        combo = self._boundary_combo(parent, state)
        assert tuple(combo.cget("values")) == expected
        assert state.track_splitter_boundary.get() == "midpoint"
        assert combo.get() == expected[0]

        combo.set("Cut at silence start")
        combo.event_generate("<<ComboboxSelected>>")
        parent.update()
        assert state.track_splitter_boundary.get() == "start"

        state.track_splitter_boundary.set("end")
        parent.update()
        assert combo.get() == "Cut at silence end"

    def test_the_labels_hint_and_cue_wording_match_the_window(
        self, parent, root, _import
    ) -> None:
        state = _make_state(root)
        _import.build(parent, state)
        labels = [str(label.cget("text")) for label in _find_labels(parent)]
        assert "Tracks go to:" in labels
        assert "Output folder (optional):" not in labels
        assert (
            "Optional. If empty, tracks go to a split folder inside the source folder."
            in labels
        )
        assert "Naming pattern:" in labels
        checks = [str(btn.cget("text")) for btn in _find_checkbuttons(parent)]
        assert "Write a CUE sheet describing the source's track starts" in checks
        assert "Write a CUE sheet beside the tracks" not in checks

    def test_the_required_naming_caption_shows_when_empty(
        self, parent, root, _import
    ) -> None:
        state = _make_state(root)
        _import.build(parent, state)
        state.track_splitter_naming.set("")
        parent.update()
        texts = [str(label.cget("text")) for label in _find_labels(parent)]
        assert "Required \u2014 enter a naming pattern." in texts

    def test_the_browse_dialog_uses_the_shared_title(
        self, parent, root, _import, monkeypatch
    ) -> None:
        from master_driver.ui.cards import _card_base

        calls = []
        monkeypatch.setattr(
            _card_base.filedialog,
            "askdirectory",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        state = _make_state(root)
        _import.build(parent, state)
        browse = next(
            btn
            for btn in _find_widgets_by_class(parent, tk.Button)
            if str(btn.cget("text")) == "Browse"
        )
        browse.invoke()
        assert calls and calls[-1].get("title") == "Select Track Splitter Output Folder"

    def test_a_bad_naming_pattern_shows_the_tool_reason(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        message = next(
            label
            for label in _find_labels(parent)
            if str(label.cget("fg")) == styles.COLOR_ERROR
        )
        assert str(message.cget("text")) == ""

        state.track_splitter_naming.set("{unknown}")
        assert "Unknown naming field" in str(message.cget("text"))

        state.track_splitter_naming.set("{track:02d} - {title}")
        assert str(message.cget("text")) == ""


# ---------------------------------------------------------------------------
# asx_card
# ---------------------------------------------------------------------------


class TestAsxCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import asx_card

        return asx_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_asx_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.asx_extractor_toggle) in v for v in variables)

    def test_scope_switch_uses_the_canonical_label(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        labels = [str(b.cget("text")) for b in _find_checkbuttons(parent)]
        assert labels.count("Include subfolders") == 1

    def test_scope_guide_link_matches_the_window(self, parent, root, _import):
        from audio_suite_shared.ui_common import GuideLink

        state = _make_state(root)
        _import.build(parent, state)
        links = _find_widgets_by_class(parent, GuideLink)
        assert any(
            link.target_key == "asx_extractor.setup.recursive"
            and str(link.cget("text")) == "Guide: Include Subfolders"
            for link in links
        )

    def test_a_scope_edit_saves_the_shared_preference(
        self, parent, root, _import, tmp_path, monkeypatch
    ):
        import audio_suite_shared.suite_config as suite_config
        from asx_extractor.utils import config as asx_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        try:
            state = _make_state(root)
            _import.build(parent, state)
            state.asx_recursive.set(True)

            assert asx_config.load_recursive() is True
            data = json.loads(config_file.read_text(encoding="utf-8"))
            assert data["asx_recursive"] is True
        finally:
            suite_config._invalidate_cache()


# ---------------------------------------------------------------------------
# cd_ripper_card
# ---------------------------------------------------------------------------


class TestCdRipperCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import cd_ripper_card

        return cd_ripper_card

    @staticmethod
    def _format_combo(parent):
        """Return the format combo, found by its title-case display names."""
        from tkinter import ttk

        from cd_ripper.core.metadata_resolver import FORMAT_OPTIONS

        return next(
            combo
            for combo in _find_widgets_by_class(parent, ttk.Combobox)
            if tuple(combo.cget("values")) == tuple(FORMAT_OPTIONS)
        )

    @staticmethod
    def _combo_by_values(parent, values):
        """Return the read-only combo whose choices are *values*."""
        from tkinter import ttk

        return next(
            combo
            for combo in _find_widgets_by_class(parent, ttk.Combobox)
            if tuple(combo.cget("values")) == tuple(values)
        )

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_cd_ripper_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.cd_ripper_toggle) in v for v in variables)

    def test_the_quality_slider_follows_the_format(self, parent, root, _import):
        """Changed in 3.4.0: the card offers the standalone window's levels."""

        from cd_ripper.core.metadata_resolver import (
            FLAC_QUALITY_ARGS,
            MP3_QUALITY_ARGS,
        )

        state = _make_state(root)
        _import.build(parent, state)
        assert state.cd_ripper_quality.get() == next(iter(FLAC_QUALITY_ARGS))
        sliders = _find_widgets_by_class(parent, tk.Scale)
        assert len(sliders) == 1
        assert float(sliders[0].cget("to")) == len(FLAC_QUALITY_ARGS) - 1

        state.cd_ripper_format.set("mp3")
        self._format_combo(parent).event_generate("<<ComboboxSelected>>")
        parent.update()

        assert state.cd_ripper_quality.get() == next(iter(MP3_QUALITY_ARGS))
        sliders = _find_widgets_by_class(parent, tk.Scale)
        assert len(sliders) == 1
        assert float(sliders[0].cget("to")) == len(MP3_QUALITY_ARGS) - 1

    def test_a_format_without_levels_offers_only_default(self, parent, root, _import):
        state = _make_state(root)
        state.cd_ripper_format.set("wav")

        _import.build(parent, state)

        assert state.cd_ripper_quality.get() == "Default"

    def test_the_verify_row_offers_the_cli_modes(self, parent, root, _import):
        """Changed in 3.4.0: the card offers the standalone window's modes."""
        from cd_ripper.core.metadata_resolver import VERIFY_MODES

        state = _make_state(root)
        _import.build(parent, state)

        verify_combo = self._combo_by_values(parent, VERIFY_MODES)
        assert verify_combo.get() == "twice"
        assert state.cd_ripper_verify.get() == "twice"

    def test_verify_choices_are_ordered_twice_accuraterip_off(
        self, parent, root, _import
    ):
        state = _make_state(root)
        _import.build(parent, state)
        combo = self._combo_by_values(parent, ("twice", "accuraterip", "off"))
        assert tuple(combo.cget("values")) == ("twice", "accuraterip", "off")

    def test_read_attempts_is_enabled_only_in_paranoid_mode(
        self, parent, root, _import
    ):
        state = _make_state(root)
        _import.build(parent, state)
        entry = next(
            entry
            for entry in _find_widgets_by_class(parent, tk.Entry)
            if str(entry.cget("textvariable")) == str(state.cd_ripper_read_attempts)
        )
        assert str(entry.cget("state")) == "disabled"
        state.cd_ripper_read_mode.set("paranoid")
        assert str(entry.cget("state")) == "normal"
        state.cd_ripper_read_mode.set("secure")
        assert str(entry.cget("state")) == "disabled"

    def test_test_and_copy_keeps_verification_on(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        state.cd_ripper_verify.set("off")
        state.cd_ripper_test_and_copy.set(True)
        assert state.cd_ripper_verify.get() == "twice"
        state.cd_ripper_verify.set("off")
        assert state.cd_ripper_test_and_copy.get() is False

    def test_the_format_list_is_the_ripper_set(self, parent, root, _import):
        """Changed in 4.1.0: title-case names on show, CLI ids stored (W2-3)."""
        from cd_ripper.core.metadata_resolver import CD_RIPPER_FORMATS, FORMAT_OPTIONS

        state = _make_state(root)
        _import.build(parent, state)
        combo = self._format_combo(parent)
        assert tuple(combo.cget("values")) == tuple(FORMAT_OPTIONS)
        assert tuple(v.lower() for v in combo.cget("values")) == CD_RIPPER_FORMATS
        assert combo.get() == "FLAC"
        assert state.cd_ripper_format.get() == "flac"

        combo.set("MP3")
        combo.event_generate("<<ComboboxSelected>>")
        parent.update()
        assert state.cd_ripper_format.get() == "mp3"

        state.cd_ripper_format.set("opus")
        parent.update()
        assert combo.get() == "Opus"

    def test_labels_match_the_window(self, parent, root, _import):
        """W2-3: the card shows the window's labels and titles."""
        state = _make_state(root)
        _import.build(parent, state)
        labels = [str(label.cget("text")) for label in _find_labels(parent)]
        labels += [str(box.cget("text")) for box in _find_checkbuttons(parent)]
        for expected in (
            "Tracks:",
            "Output Directory:",
            "Output Format:",
            "Quality:",
            "Write CUE sheet alongside ripped tracks",
            "Verify Rips:",
            "Test and copy (verify all tracks first)",
            "Read Mode:",
            "Read Attempts (Paranoid only):",
        ):
            assert expected in labels, expected
        assert "Format:" not in labels
        assert "Generate CUE sheet" not in labels
        assert "Tracks (optional):" not in labels

    def test_the_track_filter_shows_the_optional_hint_and_window_note(
        self, parent, root, _import
    ):
        """W2-3: the card names the window-only controls and the filter hint."""
        from cd_ripper.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        labels = [str(label.cget("text")) for label in _find_labels(parent)]
        assert parameters.TRACKS_HINT in labels
        assert parameters.INTERACTIVE_NOTE in labels
        assert (
            "Note: Uses its own mode setting, not the Master Driver Mode option"
            in labels
        )

    def test_read_mode_choices_match_the_window(self, parent, root, _import):
        from cd_ripper.core.metadata_resolver import READ_MODES

        state = _make_state(root)
        _import.build(parent, state)
        combo = self._combo_by_values(parent, READ_MODES)
        assert combo.get() == "secure"
        assert state.cd_ripper_read_mode.get() == "secure"

    def test_the_quality_slider_follows_a_write_trace_without_an_event(
        self, parent, root, _import
    ):
        """Changed in 3.4.0: a pre-filled format updates without an event."""
        from cd_ripper.core.metadata_resolver import (
            FLAC_QUALITY_ARGS,
            MP3_QUALITY_ARGS,
        )

        state = _make_state(root)
        _import.build(parent, state)
        slider = _find_widgets_by_class(parent, tk.Scale)[0]

        state.cd_ripper_format.set("mp3")

        assert state.cd_ripper_quality.get() == next(iter(MP3_QUALITY_ARGS))
        assert float(slider.cget("to")) == len(MP3_QUALITY_ARGS) - 1
        assert slider.winfo_exists()

        state.cd_ripper_format.set("flac")

        assert state.cd_ripper_quality.get() == next(iter(FLAC_QUALITY_ARGS))
        assert float(slider.cget("to")) == len(FLAC_QUALITY_ARGS) - 1
        assert _find_widgets_by_class(parent, tk.Scale) == [slider]


# ---------------------------------------------------------------------------
# tag_field_updater_card
# ---------------------------------------------------------------------------


class TestTagFieldUpdaterCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import tag_field_updater_card

        return tag_field_updater_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_required_hint_hides_and_shows_with_the_fields(self, parent, root, _import):
        """Changed in 3.4.0: the hint clears when the box has a pattern."""
        from audio_suite_shared import styles

        state = _make_state(root)
        _import.build(parent, state)
        hint = next(
            label
            for label in _find_labels(parent)
            if str(label.cget("fg")) == styles.COLOR_ERROR
        )
        assert str(hint.cget("text")) == ""

        state.tag_field_updater_patterns.set("")
        assert str(hint.cget("text")) == ""

        state.tag_field_updater_filename_mode.set(True)
        assert str(hint.cget("text")).startswith("Required")

        state.tag_field_updater_patterns.set("%artist% - %title%")
        assert str(hint.cget("text")) == ""

        state.tag_field_updater_patterns.set("  \n")
        assert str(hint.cget("text")).startswith("Required")

    def test_checkbutton_uses_tag_field_updater_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(
            str(state.module_toggles["tag_field_updater"]) in v for v in variables
        )

    def test_expand_button_present(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        assert len(_find_buttons_with_textvariable(parent)) >= 1

    def test_build_idempotent(self, root, _import):
        state = _make_state(root)
        p1 = tk.Frame(root)
        p2 = tk.Frame(root)
        _import.build(p1, state)
        _import.build(p2, state)
        p1.destroy()
        p2.destroy()

    def test_management_buttons_and_shared_note_are_present(
        self, parent, root, _import
    ):
        from tkinter import ttk

        from tag_field_updater.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        buttons = {
            str(button.cget("text"))
            for button in _find_widgets_by_class(parent, ttk.Button)
        }
        assert {"Load", "Save as...", "Edit..."} <= buttons
        labels = {str(label.cget("text")) for label in _find_labels(parent)}
        assert parameters.DRY_RUN_NOTE in labels
        assert parameters.PATTERNS.label in labels


class TestTagEditorCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import tag_editor_card

        return tag_editor_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_tag_editor_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.module_toggles["tag_editor"]) in v for v in variables)

    def test_expand_button_present(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        assert len(_find_buttons_with_textvariable(parent)) >= 1

    def test_build_idempotent(self, root, _import):
        state = _make_state(root)
        p1 = tk.Frame(root)
        p2 = tk.Frame(root)
        _import.build(p1, state)
        _import.build(p2, state)
        p1.destroy()
        p2.destroy()

    def test_card_note_states_no_batch_settings(self, parent, root, _import):
        from tag_editor.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        labels = [str(label.cget("text")) for label in _find_labels(parent)]
        assert parameters.NO_BATCH_SETTINGS_NOTE in labels

    def test_card_has_no_parameter_rows(self, parent, root, _import):
        from tkinter import ttk

        state = _make_state(root)
        _import.build(parent, state)
        for widget_class in (
            tk.Entry,
            tk.Scale,
            tk.Text,
            tk.Listbox,
            ttk.Combobox,
            ttk.Treeview,
        ):
            assert _find_widgets_by_class(parent, widget_class) == []


# ---------------------------------------------------------------------------
# scrubber_card
# ---------------------------------------------------------------------------


class TestScrubberCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import scrubber_card

        return scrubber_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_scrubber_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.module_toggles["scrubber"]) in v for v in variables)

    def test_preserve_lyrics_checkbutton_wired(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.scrubber_preserve_lyrics) in v for v in variables)

    def test_preserve_album_artist_checkbutton_wired(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.scrubber_preserve_album_artist) in v for v in variables)

    def test_preserve_embedded_art_checkbutton_wired(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.scrubber_preserve_embedded_art) in v for v in variables)

    def test_include_subfolders_checkbutton_wired(self, parent, root, _import):
        """The batch's Include subfolders reads the driver's own variable."""
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.scrubber_recursive) in v for v in variables)

    def test_checkbutton_labels_follow_the_canonical_order(self, parent, root, _import):
        from metadata_scrubber.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        labels = [
            str(button.cget("text"))
            for button in _find_checkbuttons(parent)
            if str(button.cget("text"))
        ]
        assert labels == [spec.label for spec in parameters.PARAMETERS]

    def test_custom_tags_note_names_the_window(self, parent, root, _import):
        from metadata_scrubber.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        texts = [str(label.cget("text")) for label in _find_labels(parent)]
        assert parameters.CUSTOM_TAGS_CARD_NOTE in texts

    def test_expand_button_can_be_invoked(self, parent, root, _import):
        """The expand/collapse button invokes without error."""
        state = _make_state(root)
        _import.build(parent, state)
        expand_btns = _find_buttons_with_textvariable(parent)
        assert len(expand_btns) >= 1
        for _ in range(3):
            expand_btns[0].invoke()


# ---------------------------------------------------------------------------
# converter_card
# ---------------------------------------------------------------------------


class TestConverterCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import converter_card

        return converter_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)

    def test_build_with_on_toggle_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(
            parent, state, on_browse_output=lambda: None, on_toggle=lambda: None
        )

    def test_converter_checkbutton_wired_to_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.converter_toggle) in v for v in variables)

    def test_delete_originals_checkbutton_wired(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.converter_delete_originals) in v for v in variables)

    def test_output_dir_entry_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)
        entries = _find_entries(parent)
        var_names = [str(e.cget("textvariable")) for e in entries]
        assert any(str(state.converter_output_dir) in v for v in var_names)

    def test_detected_label_attached_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)
        assert hasattr(state, "_converter_detected_label")

    def test_format_menu_attached_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)
        assert hasattr(state, "_converter_format_menu")

    def test_bit_depth_is_greyed_for_a_format_without_one(self, parent, root, _import):
        """Changed in 3.4.0: the card mirrors the standalone window."""
        state = _make_state(root)
        state.converter_output_format.set("mp3")
        state.converter_bit_depth.set("24")

        _import.build(parent, state, on_browse_output=lambda: None)

        assert str(state._converter_bit_depth_menu.cget("state")) == "disabled"
        assert state.converter_bit_depth.get() == "auto"

    def test_bit_depth_follows_a_write_trace_and_says_what_it_reset(
        self, parent, root, _import
    ):
        """Changed in 3.4.0: no event is needed and the reset is explained."""
        state = _make_state(root)
        state.converter_output_format.set("wav")
        state.converter_bit_depth.set("24")
        _import.build(parent, state, on_browse_output=lambda: None)
        assert str(state._converter_bit_depth_menu.cget("state")) == "normal"

        state.converter_output_format.set("mp3")

        assert str(state._converter_bit_depth_menu.cget("state")) == "disabled"
        assert state.converter_bit_depth.get() == "auto"
        texts = [str(label.cget("text")) for label in _find_labels(parent)]
        assert any("reset to auto" in text and "MP3" in text for text in texts), texts

        state.converter_output_format.set("wav")

        assert str(state._converter_bit_depth_menu.cget("state")) == "normal"
        texts = [str(label.cget("text")) for label in _find_labels(parent)]
        assert not any("reset to auto" in text for text in texts)

    def test_the_quality_list_is_the_tool_set(self, parent, root, _import):
        """Changed in 3.4.0: the quality list is the tool's own presets."""
        from tkinter import ttk

        from music_format_converter.core.ffmpeg_params import QUALITY_PRESETS

        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)
        combo = next(
            widget
            for widget in _find_widgets_by_class(parent, ttk.Combobox)
            if str(widget.cget("textvariable")) == str(state.converter_quality)
        )
        assert tuple(combo.cget("values")) == QUALITY_PRESETS

    def test_choosing_wav_enables_bit_depth_again(self, parent, root, _import):
        state = _make_state(root)
        state.converter_output_format.set("mp3")
        _import.build(parent, state, on_browse_output=lambda: None)

        state.converter_output_format.set("wav")
        state._converter_format_menu.event_generate("<<ComboboxSelected>>")
        parent.update()

        assert str(state._converter_bit_depth_menu.cget("state")) == "normal"

    def test_quality_combobox_wired_to_converter_quality(self, parent, root, _import):
        from tkinter import ttk

        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)
        combos = []

        def _collect(w):
            if isinstance(w, ttk.Combobox):
                combos.append(w)
            for child in w.winfo_children():
                _collect(child)

        _collect(parent)
        combo_var_names = [str(c.cget("textvariable")) for c in combos]
        assert any(str(state.converter_quality) in v for v in combo_var_names)

    def test_the_rate_list_is_the_tool_presets(self, parent, root, _import):
        """Changed in 3.4.0: every rate the card offers is one the tool allows."""
        from music_format_converter.core.ffmpeg_params import SAMPLE_RATE_PRESETS

        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)
        # The row prints the chosen value above the track, so the value label
        # names the variable and its block holds the slider.
        value_label = next(
            widget
            for widget in _find_widgets_by_class(parent, tk.Label)
            if str(widget.cget("textvariable")) == str(state.converter_sample_rate)
        )

        def _first_scale(widget: tk.Misc) -> tk.Scale | None:
            """Return the first slider below *widget*, or None."""
            for child in widget.winfo_children():
                if isinstance(child, tk.Scale):
                    return child
                found = _first_scale(child)
                if found is not None:
                    return found
            return None

        scale = _first_scale(value_label.master)
        assert scale is not None

        assert float(scale.cget("to")) == len(SAMPLE_RATE_PRESETS) - 1
        parent.tk.call(scale.cget("command"), str(len(SAMPLE_RATE_PRESETS) - 1))

        assert state.converter_sample_rate.get() == SAMPLE_RATE_PRESETS[-1]

    def test_the_bit_depth_list_is_the_tool_presets(self, parent, root, _import):
        """Changed in 3.4.0: the last depth is 32-bit float, as the tool has it."""
        from music_format_converter.core.ffmpeg_params import BIT_DEPTH_PRESETS

        state = _make_state(root)
        state.converter_output_format.set("wav")
        _import.build(parent, state, on_browse_output=lambda: None)

        assert state._converter_bit_depth_menu is not None
        assert float(state._converter_bit_depth_menu.cget("to")) == (
            len(BIT_DEPTH_PRESETS) - 1
        )
        parent.tk.call(
            state._converter_bit_depth_menu.cget("command"),
            str(len(BIT_DEPTH_PRESETS) - 1),
        )

        assert state.converter_bit_depth.get() == "float"

    def test_dither_checkbutton_wired(self, parent, root, _import):
        """Changed in 3.4.0: the card has the window's Dither switch."""
        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)
        variables = [str(b.cget("variable")) for b in _find_checkbuttons(parent)]

        assert any(str(state.converter_dither) in v for v in variables)

    def test_encoding_controls_wired(self, parent, root, _import):
        """Changed in 3.6.0: the card has the WP-4 encoding controls."""
        from tkinter import ttk

        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)
        combos = _find_widgets_by_class(parent, ttk.Combobox)
        combo_vars = [str(c.cget("textvariable")) for c in combos]
        assert str(state.converter_rate_mode) in combo_vars
        assert str(state.converter_resampler) in combo_vars
        assert str(state.converter_overwrite) in combo_vars
        rate_combo = next(
            c
            for c in combos
            if str(c.cget("textvariable")) == str(state.converter_rate_mode)
        )
        resampler_combo = next(
            c
            for c in combos
            if str(c.cget("textvariable")) == str(state.converter_resampler)
        )
        overwrite_combo = next(
            c
            for c in combos
            if str(c.cget("textvariable")) == str(state.converter_overwrite)
        )
        assert tuple(rate_combo.cget("values")) == ("auto", "vbr", "cbr")
        assert tuple(resampler_combo.cget("values")) == ("soxr", "swr")
        assert tuple(overwrite_combo.cget("values")) == (
            "replace",
            "skip",
            "rename",
        )
        entries = _find_widgets_by_class(parent, tk.Entry)
        assert any(
            str(e.cget("textvariable")) == str(state.converter_bitrate_kbps)
            for e in entries
        )
        checks = _find_checkbuttons(parent)
        assert any(
            str(c.cget("variable")) == str(state.converter_copy_stream) for c in checks
        )

    def test_delete_originals_and_output_dir_both_remain_independently_settable(
        self, parent, root, _import, tmp_path
    ):
        """
        Regression: this card previously disabled/cleared one field when
        the other was set, mirroring a CLI restriction (validate_args in
        cli_args.py) that has since been removed -- file_processor.py's
        delete step removes the source file independent of where the
        converted output lands, so the combination is valid. Master Driver
        must not impose a restriction the tool itself doesn't have.
        """
        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)
        state.converter_output_dir.set(str(tmp_path))
        state.converter_delete_originals.set(True)
        assert state.converter_output_dir.get() == str(tmp_path)
        assert state.converter_delete_originals.get() is True

    def test_the_canonical_window_labels_and_captions_are_shown(
        self, parent, root, _import
    ):
        """Changed in 4.1.0: W2-5 card wording and captions match the window."""
        from music_format_converter.core import parameters

        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)
        texts = [str(label.cget("text")) for label in _find_labels(parent)]
        texts += [str(box.cget("text")) for box in _find_checkbuttons(parent)]
        for expected in (
            parameters.OUTPUT_DIR.label,
            parameters.QUALITY.label,
            parameters.DELETE_ORIGINALS.label,
            parameters.NORMALIZE_MP3.label,
            parameters.TARGET_LUFS.label,
            parameters.DITHER.label,
            parameters.OVERWRITE_CARD_NOTE,
        ):
            assert expected in texts, expected
        assert any(
            str(label.cget("text")) == parameters.DELETE_WARNING
            and str(label.cget("fg")) == styles.COLOR_ERROR
            for label in _find_labels(parent)
        )
        for old in (
            "Output Directory (optional):",
            "Quality:",
            "Normalize MP3 loudness",
            "Target LUFS:",
            "Delete original files after conversion",
            "Apply TPDF dither when reducing bit depth (WAV/AIFF)",
        ):
            assert old not in texts, old

    def test_rate_mode_and_bitrate_share_one_row(self, parent, root, _import):
        """Changed in 4.1.0: W2-5 keeps the window's one-row encoding layout."""
        from tkinter import ttk

        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)
        rate_combo = next(
            combo
            for combo in _find_widgets_by_class(parent, ttk.Combobox)
            if str(combo.cget("textvariable")) == str(state.converter_rate_mode)
        )
        bitrate_entry = next(
            entry
            for entry in _find_entries(parent)
            if str(entry.cget("textvariable")) == str(state.converter_bitrate_kbps)
        )
        rate_cell = rate_combo.master
        bitrate_cell = bitrate_entry.master
        assert rate_cell is not bitrate_cell
        assert rate_cell.master is bitrate_cell.master
        assert str(rate_cell.pack_info()["side"]) == "left"
        assert str(bitrate_cell.pack_info()["side"]) == "left"

    def test_the_overwrite_rule_is_the_named_batch_exception(
        self, parent, root, _import
    ):
        """Changed in 4.1.0: W2-5 keeps Replace default and names Ask window-only."""
        from music_format_converter.core import parameters

        state = _make_state(root)
        _import.build(parent, state, on_browse_output=lambda: None)
        assert state.converter_overwrite.get() == "replace"
        assert parameters.CARD_OVERWRITE.default == "replace"
        assert "Ask" in parameters.OVERWRITE_CARD_NOTE


# ---------------------------------------------------------------------------
# undo_tag_edits_card
# ---------------------------------------------------------------------------


class TestUndoTagEditsCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import undo_tag_edits_card

        return undo_tag_edits_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state, on_open=lambda: None)

    def test_open_button_triggered(self, parent, root, _import):
        """The Open Undo button must invoke the supplied callback."""
        state = _make_state(root)
        clicked = {"count": 0}

        def on_open():
            clicked["count"] += 1

        _import.build(parent, state, on_open=on_open)

        buttons = []

        def _collect(w):
            if isinstance(w, tk.Button):
                buttons.append(w)
            for child in w.winfo_children():
                _collect(child)

        _collect(parent)
        open_btn = next(b for b in buttons if b.cget("text") == "Open Undo")
        open_btn.invoke()
        assert clicked["count"] == 1

    def test_no_checkbutton_rendered(self, parent, root, _import):
        """Undo is opened on demand, never as part of a batch run."""
        state = _make_state(root)
        _import.build(parent, state, on_open=lambda: None)
        assert _find_checkbuttons(parent) == []

    def test_build_idempotent(self, root, _import):
        state = _make_state(root)
        p1 = tk.Frame(root)
        p2 = tk.Frame(root)
        _import.build(p1, state, on_open=lambda: None)
        _import.build(p2, state, on_open=lambda: None)
        p1.destroy()
        p2.destroy()


# ---------------------------------------------------------------------------
# lyrics_manager_card
# ---------------------------------------------------------------------------


class TestLyricsManagerCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import lyrics_manager_card

        return lyrics_manager_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_lyrics_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.module_toggles["lyrics_manager"]) in v for v in variables)

    def test_provider_combobox_wired_to_state(self, parent, root, _import):
        from tkinter import ttk

        state = _make_state(root)
        _import.build(parent, state)
        combo = next(
            box
            for box in _find_widgets_by_class(parent, ttk.Combobox)
            if tuple(box.cget("values")) == ("lrclib", "sidecar")
        )
        assert str(combo.cget("state")) == "readonly"
        assert combo.get() == "lrclib"
        combo.current(1)
        combo.event_generate("<<ComboboxSelected>>")
        root.update_idletasks()
        assert state.lyrics_provider.get() == "sidecar"

    def test_provider_combobox_lists_registered_providers(
        self, parent, root, _import, monkeypatch
    ):
        from tkinter import ttk

        from lyrics_manager.core.providers.registry import _registry

        monkeypatch.setitem(_registry, "fake_probe", object)
        state = _make_state(root)
        state.lyrics_provider.set("fake_probe")
        _import.build(parent, state)
        combo = next(
            box
            for box in _find_widgets_by_class(parent, ttk.Combobox)
            if "fake_probe" in tuple(box.cget("values"))
        )
        assert tuple(combo.cget("values")) == ("fake_probe", "lrclib", "sidecar")
        assert combo.get() == "fake_probe"
        combo.current(1)
        combo.event_generate("<<ComboboxSelected>>")
        root.update_idletasks()
        assert state.lyrics_provider.get() == "lrclib"

    def test_timeout_slider_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        assert any(
            str(state.lyrics_request_timeout) in v for v in _scale_variables(parent)
        )

    def test_checkbuttons_include_lyrics_options(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.lyrics_skip_existing) in v for v in variables)
        assert any(str(state.lyrics_plain_fallback) in v for v in variables)
        assert any(str(state.lyrics_parallel) in v for v in variables)

    def test_workers_slider_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        assert any(str(state.lyrics_workers) in v for v in _scale_variables(parent))

    def test_recursive_checkbutton_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        variables = [str(b.cget("variable")) for b in _find_checkbuttons(parent)]
        assert any(str(state.lyrics_recursive) in v for v in variables)

    def test_the_labels_and_bounds_match_the_canonical_contract(
        self, parent, root, _import
    ):
        state = _make_state(root)
        _import.build(parent, state)
        texts = [str(label.cget("text")) for label in _find_labels(parent)]
        switch_texts = [str(box.cget("text")) for box in _find_checkbuttons(parent)]
        assert "Include subfolders" in switch_texts
        assert "Skip files that already have lyrics" in switch_texts
        assert (
            "Store unsynced lyrics when no synced lyrics are available" in switch_texts
        )
        assert "Parallel Processing" in switch_texts
        assert "Store plain lyrics when no synced lyrics are available" not in texts
        assert "Lyric Source:" in texts
        assert "Request Timeout (s):" in texts
        assert "Workers:" in texts
        assert "Request Timeout (s)" not in texts
        scales = _find_widgets_by_class(parent, tk.Scale)
        by_var = {str(scale.cget("variable")): scale for scale in scales}
        timeout = by_var[str(state.lyrics_request_timeout)]
        workers = by_var[str(state.lyrics_workers)]
        assert (
            float(timeout.cget("from")),
            float(timeout.cget("to")),
            float(timeout.cget("resolution")),
        ) == (1.0, 60.0, 1.0)
        assert (
            float(workers.cget("from")),
            float(workers.cget("to")),
            float(workers.cget("resolution")),
        ) == (1.0, 8.0, 1.0)

    def test_rebuilding_card_does_not_stack_preference_traces(
        self, parent, root, _import, monkeypatch
    ):
        from lyrics_manager.utils import config as lyrics_config

        state = _make_state(root)
        save = MagicMock()
        monkeypatch.setitem(lyrics_config.PREFERENCE_SAVERS, "provider", save)
        _import.build(parent, state)
        second = tk.Frame(root)
        try:
            _import.build(second, state)
            state.lyrics_provider.set("sidecar")
        finally:
            destroy_tk_tree(second)

        save.assert_called_once_with("sidecar")

    def test_build_idempotent(self, root, _import):
        state = _make_state(root)
        p1 = tk.Frame(root)
        p2 = tk.Frame(root)
        _import.build(p1, state)
        _import.build(p2, state)
        p1.destroy()
        p2.destroy()


# ---------------------------------------------------------------------------
# theme_card
# ---------------------------------------------------------------------------


class TestThemeCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import theme_card

        return theme_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_three_radio_options_created(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        radios = []

        def _collect(w):
            if isinstance(w, tk.Radiobutton):
                radios.append(w)
            for child in w.winfo_children():
                _collect(child)

        _collect(parent)
        assert len(radios) == 3

    def test_radio_values_are_light_dark_system(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        radios = []

        def _collect(w):
            if isinstance(w, tk.Radiobutton):
                radios.append(w)
            for child in w.winfo_children():
                _collect(child)

        _collect(parent)
        values = {str(r.cget("value")) for r in radios}
        assert values == {"Light", "Dark", "System"}


# ---------------------------------------------------------------------------
# palette_card
# ---------------------------------------------------------------------------


class TestPaletteCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import palette_card

        return palette_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_radio_buttons_use_palette_var(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        radios = []

        def _collect(w):
            if isinstance(w, tk.Radiobutton):
                radios.append(w)
            for child in w.winfo_children():
                _collect(child)

        _collect(parent)
        assert len(radios) >= 1
        palette_var_name = str(state.palette_var)
        for rb in radios:
            assert palette_var_name in str(rb.cget("variable"))

    def test_radio_count_matches_palettes(self, parent, root, _import):
        from audio_suite_shared.styles import PALETTES

        state = _make_state(root)
        _import.build(parent, state)
        radios = []

        def _collect(w):
            if isinstance(w, tk.Radiobutton):
                radios.append(w)
            for child in w.winfo_children():
                _collect(child)

        _collect(parent)
        assert len(radios) == len(PALETTES)

    def test_windows_accent_row_builds_when_winaccent_is_missing(
        self, parent, root, _import, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The.function-level winaccent fallback runs instead of being excluded.

        Plan D2 retired the broad ``except ImportError`` coverage exclusion:
        this card's per-palette import guard is exercisable, so the test
        executes it via a missing module and asserts the real degradation —
        the panel still builds all palette rows with the placeholder colours.
        """
        from audio_suite_shared.styles import PALETTES

        monkeypatch.setitem(sys.modules, "winaccent", None)
        state = _make_state(root)
        state.palette_var.set("Windows Accent")
        _import.build(parent, state)
        radios = []

        def _collect(w):
            if isinstance(w, tk.Radiobutton):
                radios.append(w)
            for child in w.winfo_children():
                _collect(child)

        _collect(parent)
        assert len(radios) == len(PALETTES)


# ---------------------------------------------------------------------------
# typography_card
# ---------------------------------------------------------------------------


class TestChannelToolsCardExecuted:
    @pytest.fixture(autouse=True)
    def _isolated_preferences(self, tmp_path, monkeypatch):
        """Keep the card's live preference saves away from the real config."""
        import audio_suite_shared.suite_config as suite_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        yield
        suite_config._invalidate_cache()

    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import channel_tools_card

        return channel_tools_card

    @staticmethod
    def _state(root):
        state = _make_state(root)
        state.module_toggles["channel_tools"] = tk.BooleanVar(root, value=False)
        state.channel_tools_operation = tk.StringVar(root, value="mono_mean")
        state.channel_tools_width = tk.StringVar(root, value="100")
        state.channel_tools_source_channel = tk.StringVar(root, value="left")
        state.channel_tools_invert = tk.StringVar(root, value="both")
        state.channel_tools_recursive = tk.BooleanVar(root)
        return state

    @staticmethod
    def _body(parent):
        outer = parent.winfo_children()[0]
        frames = [
            child for child in outer.winfo_children() if isinstance(child, tk.Frame)
        ]
        return frames[1]

    @staticmethod
    def _row_label(widget, levels=1):
        node = widget
        for _ in range(levels):
            parent = node.master
            if parent is None:
                return ""
            node = parent
        for sibling in node.winfo_children():
            if isinstance(sibling, tk.Label):
                text = str(sibling.cget("text"))
                if text:
                    return text
        return ""

    def _combos_by_label(self, parent):
        from tkinter import ttk

        return {
            self._row_label(combo): combo
            for combo in _find_widgets_by_class(parent, ttk.Combobox)
        }

    def _labels_in_body(self, parent):
        return [str(label.cget("text")) for label in _find_labels(self._body(parent))]

    def test_build_does_not_raise(self, parent, root, _import):
        _import.build(parent, self._state(root))

    def test_recursive_checkbutton_wired_to_state(self, parent, root, _import):
        state = self._state(root)
        _import.build(parent, state)
        variables = [str(b.cget("variable")) for b in _find_checkbuttons(parent)]
        assert any(str(state.channel_tools_recursive) in v for v in variables)

    def test_the_switch_is_built_inside_the_card(self, parent, root, _import):
        """A card builds into its own frame, never into the grid cell.

        Built on ``parent`` - the Utilities grid cell - the sub-folder switch
        packed above the card, under the REPAIR & PROCESSING caption, and the
        wiring test above could not see it: that one searches every descendant
        of the cell. This one pins where the widget lives.
        """
        state = self._state(root)
        _import.build(parent, state)

        direct = parent.winfo_children()
        assert direct, "the card built nothing - this check would pass vacuously"
        strays = [widget for widget in direct if not isinstance(widget, tk.Frame)]
        assert not strays, (
            "the card built widgets into its grid cell instead of its body: "
            + ", ".join(widget.winfo_class() for widget in strays)
        )
        variables = [
            str(button.cget("variable")) for button in _find_checkbuttons(direct[0])
        ]
        assert str(state.channel_tools_recursive) in variables, (
            "the card's own frame does not carry the sub-folder switch"
        )

    def test_the_rows_use_the_canonical_labels_in_order(self, parent, root, _import):
        _import.build(parent, self._state(root))
        labels = self._labels_in_body(parent)
        expected = [
            "Operation:",
            "Width (percent):",
            "Dual-mono source:",
            "Invert target:",
        ]
        positions = [labels.index(label) for label in expected]
        assert positions == sorted(positions)
        for old in (
            "Channel rule:",
            "Width % (stereo width):",
            "Source / invert side:",
        ):
            assert old not in labels

    def test_the_operation_lists_rule_labels_not_raw_ids(self, parent, root, _import):
        from audio_suite_shared import channel_ops

        state = self._state(root)
        _import.build(parent, state)
        combos = self._combos_by_label(parent)
        operation = combos["Operation:"]
        assert tuple(operation.cget("values")) == tuple(
            channel_ops.OPERATIONS[op].label for op in channel_ops.OPERATION_IDS
        )
        assert operation.get() == channel_ops.OPERATIONS["mono_mean"].label
        assert "mono_mean" not in tuple(operation.cget("values"))

    def test_source_and_invert_are_separate_friendly_rows(self, parent, root, _import):
        state = self._state(root)
        _import.build(parent, state)
        combos = self._combos_by_label(parent)
        assert tuple(combos["Dual-mono source:"].cget("values")) == (
            "Left",
            "Right",
        )
        assert tuple(combos["Invert target:"].cget("values")) == (
            "Both sides",
            "Left only",
            "Right only",
        )
        assert combos["Dual-mono source:"].get() == "Left"
        assert combos["Invert target:"].get() == "Both sides"

    def test_the_width_slider_has_the_canonical_bounds(self, parent, root, _import):
        state = self._state(root)
        _import.build(parent, state)
        body = self._body(parent)
        (slider,) = _find_widgets_by_class(body, tk.Scale)
        assert float(slider.cget("from")) == 0.0
        assert float(slider.cget("to")) == 400.0
        assert float(slider.cget("resolution")) == 5.0
        assert self._row_label(slider, levels=3) == "Width (percent):"

    def test_a_choice_selection_writes_the_stored_id(self, parent, root, _import):
        state = self._state(root)
        _import.build(parent, state)
        combos = self._combos_by_label(parent)

        combos["Operation:"].set("Stereo width (scale the side signal, then decode)")
        combos["Operation:"].event_generate("<<ComboboxSelected>>")
        combos["Dual-mono source:"].set("Right")
        combos["Dual-mono source:"].event_generate("<<ComboboxSelected>>")
        combos["Invert target:"].set("Left only")
        combos["Invert target:"].event_generate("<<ComboboxSelected>>")
        parent.update()

        assert state.channel_tools_operation.get() == "width"
        assert state.channel_tools_source_channel.get() == "right"
        assert state.channel_tools_invert.get() == "left"

    def test_a_stored_id_shows_its_label(self, parent, root, _import):
        from audio_suite_shared import channel_ops

        state = self._state(root)
        _import.build(parent, state)
        state.channel_tools_operation.set("dual_mono")
        state.channel_tools_source_channel.set("right")
        state.channel_tools_invert.set("left")
        parent.update()

        combos = self._combos_by_label(parent)
        assert combos["Operation:"].get() == channel_ops.OPERATIONS["dual_mono"].label
        assert combos["Dual-mono source:"].get() == "Right"
        assert combos["Invert target:"].get() == "Left only"

    def test_the_rule_sentence_follows_the_operation(self, parent, root, _import):
        """Changed in 3.4.0: the card says what the chosen rule does.

        Changed in 4.1.0: the state variable still holds the stored id, and the
        caption refreshes on every change of that id or of the width.
        """
        from audio_suite_shared import channel_ops
        from channel_tools.core.models import ChannelSettings

        state = self._state(root)
        _import.build(parent, state)
        assert ChannelSettings(operation="mono_mean").rule in [
            str(label.cget("text")) for label in _find_labels(parent)
        ]

        state.channel_tools_operation.set("width")
        parent.update()
        assert channel_ops.rule_for("width", width_percent=100.0) in [
            str(label.cget("text")) for label in _find_labels(parent)
        ]

        state.channel_tools_width.set("150")
        parent.update()
        assert channel_ops.rule_for("width", width_percent=150.0) in [
            str(label.cget("text")) for label in _find_labels(parent)
        ]


class TestCardCaptionWrap:
    """Changed in 3.4.0: a caption wraps at its card's width, not a fixed one."""

    @staticmethod
    def test_required_caption_rewraps_after_a_resize(parent, root) -> None:
        """Changed in 3.4.0: the required line uses the shared wrapping helper."""
        from master_driver.ui.cards._card_base import (
            add_required_caption,
            caption_wraplength,
            rewrap_caption,
        )

        label = add_required_caption(
            parent, "Required \u2014 a destination.", lambda: True, []
        )
        assert label.bind("<Configure>")
        rewrap_caption(label, 700)

        assert int(str(label.cget("wraplength"))) == caption_wraplength(700)
        assert label.cget("fg") == styles.COLOR_ERROR

    @staticmethod
    def test_the_required_caption_reads_the_theme_error_colour(parent, root) -> None:
        from audio_suite_shared import styles
        from master_driver.ui.cards._card_base import add_required_caption

        label = add_required_caption(parent, "Required", lambda: True, [])
        assert str(label.cget("fg")) == styles.COLOR_ERROR

    @staticmethod
    def test_the_wrap_follows_the_width_less_a_margin() -> None:
        from master_driver.ui.cards._card_base import caption_wraplength

        assert caption_wraplength(800) == 792
        assert caption_wraplength(300) == 292

    @staticmethod
    def test_a_squeezed_caption_keeps_a_readable_floor() -> None:
        from master_driver.ui.cards._card_base import caption_wraplength

        assert caption_wraplength(0) == 120


class TestDuplicateFinderCard:
    """Changed in 3.4.0: the disposition explains itself and greys the folder."""

    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import duplicate_finder_card

        return duplicate_finder_card

    def test_the_disposition_hint_and_folder_follow_the_choice(
        self, parent, root, _import
    ):
        from tkinter import ttk

        from duplicate_finder.core.disposition import LABELS

        state = _make_state(root)
        _import.build(parent, state)
        texts = [str(label.cget("text")) for label in _find_labels(parent)]
        assert LABELS["quarantine"] in texts
        # ``ttk.Combobox`` is a ``tk.Entry`` subclass, so match the variable.
        entry = next(
            entry
            for entry in _find_entries(parent)
            if str(entry.cget("textvariable")) == str(state.duplicate_quarantine_dir)
        )
        browse = next(
            button
            for button in _find_widgets_by_class(parent, tk.Button)
            if str(button.cget("text")) == "Browse"
        )
        assert str(entry.cget("state")) == "normal"
        assert str(browse.cget("state")) == "normal"

        state.duplicate_disposition.set("delete")
        disposition_combo = next(
            combo
            for combo in _find_widgets_by_class(parent, ttk.Combobox)
            if str(combo.cget("textvariable")) == str(state.duplicate_disposition)
        )
        disposition_combo.event_generate("<<ComboboxSelected>>")
        parent.update()

        from audio_suite_shared import styles

        texts = [str(label.cget("text")) for label in _find_labels(parent)]
        assert LABELS["delete"] in texts
        assert str(entry.cget("state")) == "disabled"
        assert str(browse.cget("state")) == "disabled"
        # Changed in 3.4.0: the row must look unused, not only be unusable.  A
        # disabled entry keeps its white fill and black caption otherwise.
        assert str(entry.cget("disabledbackground")) == styles.BG_READONLY
        assert str(entry.cget("bg")) == styles.BG_READONLY
        assert str(browse.cget("bg")) == styles.BG_READONLY
        caption = next(
            child
            for child in entry.master.winfo_children()
            if isinstance(child, tk.Label)
        )
        assert str(caption.cget("fg")) == styles.FG_SUB

        # The trace, not just the combobox event, keeps the row in step: a
        # pre-fill route writes the variable alone.
        state.duplicate_disposition.set("asx-stub")
        assert str(entry.cget("state")) == "disabled"
        assert str(browse.cget("state")) == "disabled"

        state.duplicate_disposition.set("quarantine")
        assert str(entry.cget("state")) == "normal"
        assert str(browse.cget("state")) == "normal"
        assert str(entry.cget("bg")) == styles.BG_WHITE
        assert str(browse.cget("bg")) == styles.get_main()
        assert str(caption.cget("fg")) == styles.FG_MAIN


class TestTypographyCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import typography_card

        return typography_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_nine_spinboxes_created(self, parent, root, _import):
        from tkinter import ttk

        state = _make_state(root)
        _import.build(parent, state)
        spinboxes = []

        def _collect(w):
            if isinstance(w, ttk.Spinbox):
                spinboxes.append(w)
            for child in w.winfo_children():
                _collect(child)

        _collect(parent)
        assert len(spinboxes) == 9

    def test_font_combo_wired_to_font_family_var(self, parent, root, _import):
        from tkinter import ttk

        state = _make_state(root)
        _import.build(parent, state)
        combos = []

        def _collect(w):
            if isinstance(w, ttk.Combobox):
                combos.append(w)
            for child in w.winfo_children():
                _collect(child)

        _collect(parent)
        assert len(combos) >= 1
        combo_var_names = [str(c.cget("textvariable")) for c in combos]
        assert any(str(state.font_family_var) in v for v in combo_var_names)


# ---------------------------------------------------------------------------
# Consolidated shell (iteration-7 B2): the simple-card family must execute
# its build() and wire the correct toggle/state vars — the audit A4's
# "file-exists check" failure mode is a test failure after this item.
# ---------------------------------------------------------------------------


class TestLibraryStatsCardExecuted:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import library_stats_card

        return library_stats_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_library_stats_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.library_stats_toggle) in v for v in variables)


class TestFingerprinterCardExecuted:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import fingerprinter_card

        return fingerprinter_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_fingerprinter_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.module_toggles["fingerprinter"]) in v for v in variables)

    def test_lookup_and_threshold_wired(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.fingerprinter_lookup) in v for v in variables)
        assert any(
            str(state.fingerprinter_threshold) in v for v in _scale_variables(parent)
        )

    def test_include_subfolders_checkbutton_bound(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        assert any(
            "Include subfolders" == str(b.cget("text"))
            and str(state.fingerprinter_recursive) == str(b.cget("variable"))
            for b in btns
        )

    def test_canonical_controls_use_the_window_labels(self, parent, root, _import):
        from audio_fingerprinter.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        texts = [str(b.cget("text")) for b in _find_checkbuttons(parent)]
        texts += [str(label.cget("text")) for label in _find_labels(parent)]
        for spec in parameters.PARAMETERS:
            assert spec.label in texts, spec.label

    def test_extra_switches_bind_their_state_variables(self, parent, root, _import):
        from audio_fingerprinter.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        bound = {
            str(b.cget("text")): str(b.cget("variable"))
            for b in _find_checkbuttons(parent)
        }
        assert bound[parameters.SUBMIT_ISRC.label] == str(
            state.fingerprinter_submit_isrc
        )
        assert bound[parameters.ALBUM_MATCH.label] == str(
            state.fingerprinter_album_mode
        )

    def test_secret_fields_are_masked_and_region_entry_is_wired(
        self, parent, root, _import
    ):
        state = _make_state(root)
        state.fingerprinter_api_key.set("key")
        state.fingerprinter_mb_token.set("token")
        state.fingerprinter_mbid_region.set("GB")
        _import.build(parent, state)
        entries = {str(e.cget("textvariable")): e for e in _find_entries(parent)}
        assert str(entries[str(state.fingerprinter_api_key)].cget("show")) == "*"
        assert str(entries[str(state.fingerprinter_mb_token)].cget("show")) == "*"
        assert str(entries[str(state.fingerprinter_mbid_region)].get()) == "GB"
        button_texts = [
            str(b.cget("text")) for b in _find_widgets_by_class(parent, tk.Button)
        ]
        assert "Save Key" in button_texts
        assert "Save Token" in button_texts
        assert button_texts.count("Clear") == 2

    def test_dependent_switches_follow_their_prerequisites(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        buttons = {str(b.cget("variable")): b for b in _find_checkbuttons(parent)}
        mbids = buttons[str(state.fingerprinter_write_mbids)]
        isrc = buttons[str(state.fingerprinter_write_isrc)]
        submit = buttons[str(state.fingerprinter_submit_isrc)]
        assert str(mbids.cget("state")) == "disabled"
        assert str(isrc.cget("state")) == "disabled"
        assert str(submit.cget("state")) == "disabled"
        state.fingerprinter_write_tags.set(True)
        assert str(mbids.cget("state")) == "normal"
        assert str(isrc.cget("state")) == "disabled"
        state.fingerprinter_write_mbids.set(True)
        state.fingerprinter_musicbrainz.set(True)
        assert str(isrc.cget("state")) == "normal"
        assert str(submit.cget("state")) == "normal"
        state.fingerprinter_write_isrc.set(True)
        state.fingerprinter_submit_isrc.set(True)
        state.fingerprinter_write_tags.set(False)
        assert state.fingerprinter_write_mbids.get() is False
        assert state.fingerprinter_write_isrc.get() is False
        assert state.fingerprinter_submit_isrc.get() is True
        state.fingerprinter_musicbrainz.set(False)
        assert state.fingerprinter_submit_isrc.get() is False
        assert str(submit.cget("state")) == "disabled"

    def test_api_key_save_and_clear_reach_the_store(
        self, parent, root, _import, monkeypatch
    ):
        saved: list[str] = []
        cleared: list[str] = []
        monkeypatch.setattr(
            _import.api_key_store, "save_api_key", lambda value: saved.append(value)
        )
        monkeypatch.setattr(
            _import.api_key_store, "clear_api_key", lambda: cleared.append("x")
        )
        monkeypatch.setattr(
            _import.api_key_store, "describe_source", lambda: "stored caption"
        )
        state = _make_state(root)
        _import.build(parent, state)
        state.fingerprinter_api_key.set("  secret  ")
        buttons = {
            str(b.cget("text")): b for b in _find_widgets_by_class(parent, tk.Button)
        }
        buttons["Save Key"].invoke()
        assert saved == ["secret"]
        assert state.fingerprinter_api_key.get() == ""
        assert state.fingerprinter_api_key_status.get() == "stored caption"
        clear_buttons = [
            b
            for b in _find_widgets_by_class(parent, tk.Button)
            if str(b.cget("text")) == "Clear"
        ]
        clear_buttons[0].invoke()
        assert cleared == ["x"]

    def test_mb_token_save_and_clear_reach_the_store(
        self, parent, root, _import, monkeypatch
    ):
        saved: list[str] = []
        cleared: list[str] = []
        monkeypatch.setattr(
            _import.mb_token_store, "save_token", lambda value: saved.append(value)
        )
        monkeypatch.setattr(
            _import.mb_token_store, "clear_token", lambda: cleared.append("x")
        )
        monkeypatch.setattr(
            _import.mb_token_store, "describe_source", lambda: "token caption"
        )
        state = _make_state(root)
        _import.build(parent, state)
        state.fingerprinter_mb_token.set(" tok ")
        buttons = {
            str(b.cget("text")): b for b in _find_widgets_by_class(parent, tk.Button)
        }
        buttons["Save Token"].invoke()
        assert saved == ["tok"]
        assert state.fingerprinter_mb_token.get() == ""
        assert state.fingerprinter_mb_token_status.get() == "token caption"
        clear_buttons = [
            b
            for b in _find_widgets_by_class(parent, tk.Button)
            if str(b.cget("text")) == "Clear"
        ]
        clear_buttons[-1].invoke()
        assert cleared == ["x"]

    def test_sliders_use_the_canonical_labels_bounds_and_steps(
        self, parent, root, _import
    ):
        state = _make_state(root)
        _import.build(parent, state)
        scales = {
            str(s.cget("variable")): s for s in _find_widgets_by_class(parent, tk.Scale)
        }
        threshold = scales[str(state.fingerprinter_threshold)]
        max_length = scales[str(state.fingerprinter_max_length)]
        assert float(threshold.cget("from")) == 0.0
        assert float(threshold.cget("to")) == 1.0
        assert float(threshold.cget("resolution")) == 0.05
        assert float(max_length.cget("from")) == 1.0
        assert float(max_length.cget("to")) == 600.0
        assert float(max_length.cget("resolution")) == 1.0


class TestFileReorganizerCardExecuted:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import file_reorganizer_card

        return file_reorganizer_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_file_reorganizer_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(
            str(state.module_toggles["file_reorganizer"]) in v for v in variables
        )

    def test_output_dir_entry_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        entries = _find_entries(parent)
        var_names = [str(e.cget("textvariable")) for e in entries]
        assert any(str(state.file_reorg_output_dir) in v for v in var_names)

    def test_destination_label_is_the_canonical_one(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        labels = [str(label.cget("text")) for label in _find_labels(parent)]
        assert "Destination Directory:" in labels
        assert "Output Directory:" not in labels
        assert "Specific Artists Pattern:" in labels
        assert "Various Artists Pattern:" in labels
        assert "Specific Artist Pattern:" not in labels

    def test_the_destination_is_marked_required(self, parent, root, _import):
        """Changed in 3.4.0: the card says the folder is required."""
        from audio_suite_shared import styles

        state = _make_state(root)
        _import.build(parent, state)
        required = [
            label
            for label in _find_labels(parent)
            if str(label.cget("text")).startswith("Required")
        ]
        assert len(required) == 1
        assert "destination" in str(required[0].cget("text")).lower()
        assert str(required[0].cget("fg")) == styles.COLOR_ERROR

        state.file_reorg_output_dir.set("/music/organised")
        assert str(required[0].cget("text")) == ""
        state.file_reorg_output_dir.set("")
        assert str(required[0].cget("text")).startswith("Required")

        from master_driver.ui.cards._card_base import caption_wraplength, rewrap_caption

        rewrap_caption(required[0], 700)
        assert int(str(required[0].cget("wraplength"))) == caption_wraplength(700)

    def test_action_combo_shows_copy_move_and_stores_ids(self, parent, root, _import):
        from tkinter import ttk

        state = _make_state(root)
        state.file_reorg_action.set("copy")
        _import.build(parent, state)
        combo = next(
            widget
            for widget in _find_widgets_by_class(parent, ttk.Combobox)
            if tuple(widget.cget("values")) == ("Copy", "Move")
        )
        assert combo.get() == "Copy"
        assert state.file_reorg_action.get() == "copy"

        combo.set("Move")
        combo.event_generate("<<ComboboxSelected>>")
        parent.update()
        assert state.file_reorg_action.get() == "move"

        state.file_reorg_action.set("copy")
        parent.update()
        assert combo.get() == "Copy"

    def test_multiline_pattern_boxes_show_and_store_both_templates(
        self, parent, root, _import
    ):
        state = _make_state(root)
        state.file_reorg_specific_pattern.set("A/%album%\nB/%artist%")
        state.file_reorg_various_pattern.set("Various/%album%")
        _import.build(parent, state)
        boxes = _find_widgets_by_class(parent, tk.Text)
        assert len(boxes) == 2
        row_labels = []
        for box in boxes:
            labels = [
                str(child.cget("text"))
                for child in box.master.winfo_children()
                if isinstance(child, tk.Label)
            ]
            row_labels.append(labels[0])
        assert row_labels == [
            "Specific Artists Pattern:",
            "Various Artists Pattern:",
        ]
        assert boxes[0].get("1.0", "end-1c") == "A/%album%\nB/%artist%"
        assert boxes[1].get("1.0", "end-1c") == "Various/%album%"

        state.file_reorg_specific_pattern.set("C/%title%")
        parent.update()
        assert boxes[0].get("1.0", "end-1c") == "C/%title%"

        boxes[1].delete("1.0", tk.END)
        boxes[1].insert("1.0", "D/%artist%")
        boxes[1].edit_modified(True)
        boxes[1].event_generate("<<Modified>>")
        parent.update()
        assert state.file_reorg_various_pattern.get() == "D/%artist%"

    def test_browse_dialog_uses_the_shared_title(
        self, parent, root, _import, monkeypatch
    ):
        from master_driver.ui.cards import _card_base

        calls = []
        monkeypatch.setattr(
            _card_base.filedialog,
            "askdirectory",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        state = _make_state(root)
        _import.build(parent, state)
        browse = next(
            btn
            for btn in _find_widgets_by_class(parent, tk.Button)
            if str(btn.cget("text")) == "Browse"
        )
        browse.invoke()
        assert calls and calls[-1].get("title") == "Select Destination Directory"


class TestAlbumArtNormalizerCardExecuted:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import album_art_normalizer_card

        return album_art_normalizer_card

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_album_art_normalizer_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(
            str(state.module_toggles["album_art_normalizer"]) in v for v in variables
        )

    def test_recursive_checkbutton_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        variables = [str(b.cget("variable")) for b in _find_checkbuttons(parent)]
        assert any(str(state.art_normalizer_recursive) in v for v in variables)

    def test_no_own_mode_note(self, parent, root, _import):
        """The card follows the Master Driver Mode option; no own-mode note."""
        state = _make_state(root)
        _import.build(parent, state)
        labels = [str(label.cget("text")).lower() for label in _find_labels(parent)]
        assert not any("own mode" in text for text in labels)

    def test_size_is_a_slider_over_the_four_stops(self, parent, root, _import):
        """Changed in 3.3.0: Target Size is a slider, not a drop-down."""
        state = _make_state(root)
        _import.build(parent, state)

        scale = next(
            widget
            for widget in _find_widgets_by_class(parent, tk.Scale)
            if getattr(widget, "_bound_stored_variable", None)
            is state.art_normalizer_size
        )
        block = scale.master.master
        value_label = block.winfo_children()[0]
        assert isinstance(value_label, tk.Label)
        shown = value_label.cget("textvariable")
        assert state.art_normalizer_size.get() == "800"
        assert str(parent.getvar(str(shown))) == "800×800"

        parent.tk.call(scale.cget("command"), "3")
        assert state.art_normalizer_size.get() == "1200"
        assert str(parent.getvar(str(shown))) == "1200×1200"
        parent.tk.call(scale.cget("command"), "0")
        assert state.art_normalizer_size.get() == "600"
        assert str(parent.getvar(str(shown))) == "600×600"

        # A value written from elsewhere (a saved restore or the driver) moves
        # the label with it.
        state.art_normalizer_size.set("1000")
        assert str(parent.getvar(str(shown))) == "1000×1000"

    def test_resolution_row_has_the_shared_label_and_span(self, parent, root, _import):
        """Changed in 4.1.0: W2-4 shows the window's label and 600 to 1200 px."""
        state = _make_state(root)
        _import.build(parent, state)
        labels = [str(label.cget("text")) for label in _find_labels(parent)]
        assert "Embedded Image Resolution:" in labels
        assert "600 to 1200 px" in labels


class TestRestorationCardExecuted:
    @pytest.fixture(autouse=True)
    def _isolated_preferences(self, tmp_path, monkeypatch):
        """Keep the card's live preference saves away from the real config."""
        import audio_suite_shared.suite_config as suite_config

        config_file = tmp_path / "audio_suite_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        yield
        suite_config._invalidate_cache()

    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import restoration_card

        return restoration_card

    @staticmethod
    def _state(root):
        state = _make_state(root)
        state.module_toggles["restoration"] = tk.BooleanVar(root, value=False)
        return state

    def test_build_does_not_raise(self, parent, root, _import):
        _import.build(parent, self._state(root))

    def test_recursive_checkbutton_wired_to_state(self, parent, root, _import):
        state = self._state(root)
        _import.build(parent, state)
        variables = [str(b.cget("variable")) for b in _find_checkbuttons(parent)]
        assert any(str(state.restoration_recursive) in v for v in variables)

    def test_canonical_labels_and_diagnose_note(self, parent, root, _import):
        from restoration.core import parameters

        _import.build(parent, self._state(root))
        labels = [str(label.cget("text")) for label in _find_labels(parent)]
        labels += [str(b.cget("text")) for b in _find_checkbuttons(parent)]
        for label in (
            "Include subfolders",
            "Stages:",
            "Mode:",
            "Clipping threshold:",
            "Max plateau width (ms):",
            "Click ratio over median:",
            "Max click width (ms):",
            "Minimum drift (cents):",
            "Reverb time (s):",
        ):
            assert label in labels, label
        assert parameters.DIAGNOSE_CARD_NOTE in labels
        assert parameters.STAGES_HINT in labels
        assert "Stages (optional):" not in labels
        assert "Repair mode:" not in labels
        assert "Chain presets:" not in labels

    def test_stage_editor_replaces_the_free_text_entry(self, parent, root, _import):
        state = self._state(root)
        _import.build(parent, state)
        entries = _find_entries(parent)
        assert all(
            str(entry.cget("textvariable")) != str(state.restore_stages)
            for entry in entries
        )
        listboxes = _find_widgets_by_class(parent, tk.Listbox)
        assert len(listboxes) == 1
        listbox = listboxes[0]
        assert listbox.master.winfo_children()[0].cget("text") == "Stages:"
        buttons = [
            str(button.cget("text"))
            for button in _find_widgets_by_class(parent, tk.Button)
        ]
        assert {"Add Stage", "Remove", "Up", "Down"} <= set(buttons)
        assert "Diagnose" not in buttons

    def test_stage_editor_buttons_update_the_shared_value(self, parent, root, _import):
        from restoration.utils import config as prefs

        state = self._state(root)
        _import.build(parent, state)
        listbox = _find_widgets_by_class(parent, tk.Listbox)[0]
        buttons = {
            str(button.cget("text")): button
            for button in _find_widgets_by_class(parent, tk.Button)
        }
        state.restore_mode.set("decrackle")
        buttons["Add Stage"].invoke()
        assert state.restore_stages.get() == "decrackle"
        assert [listbox.get(i) for i in range(listbox.size())] == ["decrackle"]
        assert prefs.load_stages() == "decrackle"
        state.restore_mode.set("declip")
        buttons["Add Stage"].invoke()
        assert state.restore_stages.get() == "decrackle,declip"
        listbox.selection_clear(0, tk.END)
        listbox.selection_set(1)
        buttons["Up"].invoke()
        assert state.restore_stages.get() == "declip,decrackle"
        buttons["Remove"].invoke()
        assert state.restore_stages.get() == "decrackle"
        assert prefs.load_stages() == "decrackle"


class TestStemSeparatorCard:
    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import stem_separator_card

        return stem_separator_card

    @staticmethod
    def _browse_button(parent) -> tk.Button:
        buttons = [
            b
            for b in _find_widgets_by_class(parent, tk.Button)
            if b.cget("text") == "Browse"
        ]
        assert len(buttons) == 1, f"expected one Browse button, found {len(buttons)}"
        return buttons[0]

    def test_build_does_not_raise(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)

    def test_checkbutton_uses_stem_separator_toggle(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        btns = _find_checkbuttons(parent)
        variables = [str(b.cget("variable")) for b in btns]
        assert any(str(state.module_toggles["stem_separator"]) in v for v in variables)

    def test_scope_checkbutton_wired_to_state(self, parent, root, _import):
        """The batch's Include subfolders reads the driver's own variable."""
        state = _make_state(root)
        _import.build(parent, state)
        variables = [str(b.cget("variable")) for b in _find_checkbuttons(parent)]
        assert any(str(state.stem_recursive) in v for v in variables)

    def test_output_dir_entry_wired_to_state(self, parent, root, _import):
        state = _make_state(root)
        _import.build(parent, state)
        entries = _find_entries(parent)
        var_names = [str(e.cget("textvariable")) for e in entries]
        assert any(str(state.stem_separator_output_dir) in v for v in var_names)

    def test_required_field_hint_is_shown(self, parent, root, _import):
        """The card states the rule the arg builder enforces, before a launch."""
        from stem_separator.core import parameters

        state = _make_state(root)
        _import.build(parent, state)
        texts = [str(label.cget("text")) for label in _find_labels(parent)]
        assert parameters.REQUIRED_HINT in texts

    def test_model_and_device_rows_precede_stems(self, parent, root, _import):
        """Dependency order: the model decides the stems, so it comes first."""
        state = _make_state(root)
        _import.build(parent, state)
        texts = [str(label.cget("text")).strip() for label in _find_labels(parent)]
        model_at = texts.index("Demucs model:")
        device_at = texts.index("Device:")
        stems_at = texts.index("Stems")
        assert model_at < stems_at
        assert device_at < stems_at

    def test_group_headings_and_shared_labels(self, parent, root, _import):
        """W4-5: the card shows the window's labels and three group headings."""
        state = _make_state(root)
        _import.build(parent, state)
        texts = [str(label.cget("text")).strip() for label in _find_labels(parent)]
        headings = [
            text for text in texts if text in ("Output", "Model and device", "Stems")
        ]
        assert headings == ["Output", "Model and device", "Stems"]
        assert "Stem output folder:" in texts
        assert "Demucs model:" in texts
        assert "Also write the mix" in [
            str(button.cget("text")) for button in _find_checkbuttons(parent)
        ]
        assert "Output Folder:" not in texts
        assert "Model:" not in texts
        assert not any(text.startswith("  ") for text in texts)

    def test_browse_button_fills_the_output_dir(self, parent, root, _import, tmp_path):
        """The card's Browse action writes the chosen folder into the state var."""
        state = _make_state(root)
        _import.build(parent, state)
        chosen = tmp_path / "stems"
        chosen.mkdir()
        with patch(
            "master_driver.ui.cards._card_base.filedialog.askdirectory",
            return_value=str(chosen),
        ) as ask:
            self._browse_button(parent).invoke()
        assert state.stem_separator_output_dir.get() == str(chosen)
        assert ask.call_args.kwargs["title"] == "Select Stem Output Directory"

    def test_browse_button_starts_from_the_current_value(
        self, parent, root, _import, tmp_path
    ):
        """A re-browse opens where the entry currently points, not at default."""
        state = _make_state(root)
        state.stem_separator_output_dir.set(str(tmp_path))
        _import.build(parent, state)
        with patch(
            "master_driver.ui.cards._card_base.filedialog.askdirectory",
            return_value="",
        ) as ask:
            self._browse_button(parent).invoke()
        assert ask.call_args.kwargs["initialdir"] == str(tmp_path)

    def test_browse_ignores_a_current_value_that_is_not_a_folder(
        self, parent, root, _import, tmp_path
    ):
        """Typed text that is not a real folder must not reach the dialog."""
        state = _make_state(root)
        state.stem_separator_output_dir.set(str(tmp_path / "not-there-yet"))
        _import.build(parent, state)
        with patch(
            "master_driver.ui.cards._card_base.filedialog.askdirectory",
            return_value="",
        ) as ask:
            self._browse_button(parent).invoke()
        assert ask.call_args.kwargs["initialdir"] == ""
        assert state.stem_separator_output_dir.get() == str(tmp_path / "not-there-yet")

    def test_cancelled_browse_keeps_the_current_value(
        self, parent, root, _import, tmp_path
    ):
        """An empty dialog result must not blank a destination already chosen."""
        state = _make_state(root)
        state.stem_separator_output_dir.set(str(tmp_path))
        _import.build(parent, state)
        with patch(
            "master_driver.ui.cards._card_base.filedialog.askdirectory",
            return_value="",
        ):
            self._browse_button(parent).invoke()
        assert state.stem_separator_output_dir.get() == str(tmp_path)


# ── Theme-conformance: effective text contrast (T-01) ────────────────────────
#
# These two cards hand-build their bodies instead of going through
# ``build_simple_card``, and both forgot the foreground half of a Checkbutton's
# palette: a themed ``bg`` with no ``fg`` keeps Tk's own default
# (``SystemWindowText``, black), which measures 1.26:1 on the Dark body while
# its neighbours pass ``fg=styles.FG_MAIN``.  The assertions below read the
# *effective* pair back off each widget and resolve it through ``winfo_rgb()``,
# so a symbolic default is measured as the colour the display actually paints;
# asserting the ``styles`` constants would pass on the broken build, because the
# bug is precisely a keyword the code did not pass.
#
# Changed in 2.3.1: locks the four-theme-state text contrast for the BPM
# Analyzer and Lyrics Manager cards (PLAN_restoration_2026-10-31.md T-01).

#: WCAG AA for body text.
_MIN_TEXT_CONTRAST = 4.5

#: ``(theme mode, what the OS reports)``.  ``None`` leaves the real probe in
#: place; the two ``System`` states patch ``styles._get_system_theme`` rather
#: than ``os.name`` (AGENTS.md, *Verification Tooling Traps*).
_CARD_THEME_STATES: tuple[tuple[str, str | None], ...] = (
    ("Light", None),
    ("Dark", None),
    ("System", "Light"),
    ("System", "Dark"),
)


@contextmanager
def _default_palette() -> Iterator[None]:
    """Pin the shipped default palette while the four states are measured.

    A live Windows-accent palette is read from the OS registry by another
    module's tests, and its light tint then decides ``BG_LIGHT`` - so the same
    assertion would measure a different suite in Light depending on test order.
    The pairs this module locks are the theme's; contrast across every palette
    is a separate sweep.
    """
    previous = styles.get_active_palette_name()
    styles.set_active_palette(styles.DEFAULT_PALETTE)
    try:
        yield
    finally:
        # Restoring the palette re-applies whatever theme is current, so this
        # must run after the caller has restored the theme it changed.
        styles.set_active_palette(previous)


def _resolved_rgb(widget: tk.Misc, colour: str) -> tuple[int, int, int]:
    """The 8-bit RGB a colour name paints as, symbolic names included."""
    red, green, blue = widget.winfo_rgb(colour)
    return (red // 256, green // 256, blue // 256)


def _relative_luminance(colour: tuple[int, int, int]) -> float:
    """WCAG relative luminance of an 8-bit sRGB triple."""
    linear: list[float] = []
    for value in colour:
        scaled = value / 255
        linear.append(
            scaled / 12.92 if scaled <= 0.03928 else ((scaled + 0.055) / 1.055) ** 2.4
        )
    red, green, blue = linear
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast_ratio(widget: tk.Misc, foreground: str, background: str) -> float:
    """How far *foreground* sits from *background* on *widget*'s display."""
    lighter, darker = sorted(
        (
            _relative_luminance(_resolved_rgb(widget, foreground)),
            _relative_luminance(_resolved_rgb(widget, background)),
        ),
        reverse=True,
    )
    return (lighter + 0.05) / (darker + 0.05)


def _text_widgets(widget: tk.Misc) -> list[tk.Misc]:
    """Every widget at or under *widget* that paints text the user reads."""
    found: list[tk.Misc] = []
    keys = widget.keys()
    label = str(widget.cget("text")) if "text" in keys else ""
    variable = str(widget.cget("textvariable")) if "textvariable" in keys else ""
    if label.strip() or variable.strip():
        found.append(widget)
    elif widget.winfo_class() in {"Entry", "Text"}:
        found.append(widget)
    for child in widget.winfo_children():
        found.extend(_text_widgets(child))
    return found


def _text_states(widget: tk.Misc) -> list[tuple[str, str, str]]:
    """``(state, foreground, background)`` pairs *widget* can show text in."""
    foreground = str(widget.cget("foreground"))
    background = str(widget.cget("background"))
    states = [("normal", foreground, background)]
    # Only the toggle widgets: an Entry's disabled colours belong to the
    # repo-wide sweep (T-02), and the reported defect is a Checkbutton's.
    if widget.winfo_class() in {"Checkbutton", "Radiobutton"}:
        states.append(
            (
                "active",
                str(widget.cget("activeforeground")),
                str(widget.cget("activebackground")),
            )
        )
        states.append(("disabled", str(widget.cget("disabledforeground")), background))
    return states


def _widget_name(widget: tk.Misc) -> str:
    """A short, human-readable identification of *widget* for a failure line."""
    keys = widget.keys()
    text = str(widget.cget("text")) if "text" in keys else ""
    if not text.strip() and "textvariable" in keys:
        text = f"<{widget.cget('textvariable')}>"
    text = text.splitlines()[0][:48] if text.splitlines() else ""
    return f"{widget.winfo_class()} {text!r}"


class TestCardTextFollowsTheTheme:
    """Both hand-built cards clear WCAG AA in all four theme states."""

    @staticmethod
    def _build(card_name: str, parent: tk.Frame, state: AppState) -> None:
        """Build the named card into *parent* through its real entry point."""
        import importlib

        card = importlib.import_module(f"master_driver.ui.cards.{card_name}_card")
        card.build(parent, state)

    @pytest.mark.parametrize("card_name", ("bpm", "lyrics_manager"))
    @pytest.mark.parametrize(
        ("mode", "os_theme"),
        _CARD_THEME_STATES,
        ids=("Light", "Dark", "System->Light", "System->Dark"),
    )
    def test_every_text_widget_meets_wcag_aa(
        self,
        parent: tk.Frame,
        root: tk.Tk,
        monkeypatch: pytest.MonkeyPatch,
        card_name: str,
        mode: str,
        os_theme: str | None,
    ) -> None:
        """A themed background without a matching foreground is unreadable."""
        if os_theme is not None:
            monkeypatch.setattr(styles, "_get_system_theme", lambda: os_theme)
        theme_before = styles.THEME_MODE
        with _default_palette():
            styles.set_theme_mode(mode)
            try:
                self._build(card_name, parent, AppState(root))
                measured = [
                    (
                        widget,
                        name,
                        foreground,
                        background,
                        _contrast_ratio(widget, foreground, background),
                    )
                    for widget in _text_widgets(parent)
                    for name, foreground, background in _text_states(widget)
                ]
            finally:
                styles.set_theme_mode(theme_before)

        assert measured, f"the {card_name} card rendered no text to measure"
        failures = [
            f"{_widget_name(widget)} ({state_name}): "
            f"{foreground} on {background} = {ratio:.2f}:1"
            for widget, state_name, foreground, background, ratio in measured
            if ratio < _MIN_TEXT_CONTRAST
        ]
        state_label = f"{mode} (OS reports {os_theme})" if os_theme else mode
        assert not failures, (
            f"{card_name} card in {state_label} - text below "
            f"{_MIN_TEXT_CONTRAST}:1:\n  " + "\n  ".join(failures)
        )

    def test_the_system_dark_state_really_goes_dark(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Guard: the ``System``->Dark case must not measure the Light palette."""
        monkeypatch.setattr(styles, "_get_system_theme", lambda: "Dark")
        theme_before = styles.THEME_MODE
        styles.set_theme_mode("System")
        try:
            assert styles.BG_WHITE == "#1e1e1e"
            assert styles.FG_MAIN == "#ffffff"
        finally:
            styles.set_theme_mode(theme_before)


# ── Card layout contract (3.3.0) ─────────────────────────────────────────────
#
# Three rules hold for every card, and each is frozen here rather than in a
# per-card test: the scan-scope switch is the body's first line, every numeric
# setting is a slider bound to its state variable (never a typed field), and
# every output-directory field offers a Browse button.

#: Card module -> the state variable behind its leading scope switch.
_SCOPE_CARDS: dict[str, str] = {
    "album_art_normalizer": "art_normalizer_recursive",
    "album_genre": "album_genre_recursive",
    "art": "art_sync_recursive",
    "artwork": "artwork_recursive",
    "asx": "asx_recursive",
    "bpm": "bpm_recursive",
    "channel_tools": "channel_tools_recursive",
    "fingerprinter": "fingerprinter_recursive",
    "genre_sync": "genre_sync_recursive",
    "key": "key_recursive",
    "lyrics_manager": "lyrics_recursive",
    "mood_analyzer": "mood_recursive",
    "replaygain": "rg_recursive",
    "restoration": "restoration_recursive",
    "scrubber": "scrubber_recursive",
    "stem_separator": "stem_recursive",
    "tempo": "tempo_recursive",
}

#: Card module -> every numeric setting it renders, all of which are sliders.
_SLIDER_CARDS: dict[str, tuple[str, ...]] = {
    "album_art_normalizer": ("art_normalizer_size",),
    "album_genre": ("album_genre_coverage",),
    "art": ("art_res", "art_min_dim", "art_match_threshold"),
    "audio_joiner": ("audio_joiner_gap_ms", "audio_joiner_crossfade_ms"),
    "bpm": ("bpm_range_min", "bpm_range_max", "bpm_duration", "bpm_workers"),
    "channel_tools": ("channel_tools_width",),
    "converter": ("converter_target_lufs",),
    "duplicate_finder": ("duplicate_threshold",),
    "fingerprinter": ("fingerprinter_threshold", "fingerprinter_max_length"),
    "key": ("key_duration", "key_workers"),
    "lyrics_manager": ("lyrics_request_timeout", "lyrics_workers"),
    "mood_analyzer": ("mood_duration", "mood_workers"),
    "pitch_time": ("pitch_time_rate", "pitch_time_semitones"),
    "replaygain": ("rg_lufs",),
    "restoration": (
        "restore_threshold",
        "restore_max_run",
        "restore_crackle_ratio",
        "restore_crackle_max_ms",
        "restore_wow_drift",
        "restore_dereverb_rt60",
    ),
    "spectral_repair": ("spectral_repair_db", "spectral_repair_n_fft"),
    "spectral_viewer": ("spectral_n_fft", "spectral_db_range"),
    "track_splitter": (
        "track_splitter_min_silence",
        "track_splitter_silence_db",
        "track_splitter_min_track",
    ),
}

#: Card module -> the optional output-file fields it lets the user browse.
_EXPORT_CARDS: dict[str, tuple[str, ...]] = {
    "library_stats": (
        "library_stats_export_csv",
        "library_stats_export_json",
        "library_stats_export_m3u",
        "library_stats_export_html",
        "library_stats_export_rekordbox",
    ),
}

#: Card module -> the output-directory state variable it lets the user browse.
_FOLDER_CARDS: dict[str, str] = {
    "cd_ripper": "cd_ripper_output_dir",
    "duplicate_finder": "duplicate_quarantine_dir",
    "file_reorganizer": "file_reorg_output_dir",
    "spectral_viewer": "spectral_output_dir",
    "stem_separator": "stem_separator_output_dir",
    # Changed in 3.6.0: the Waveform Editor card's output folder (WP-1).
    "waveform_editor": "waveform_output_dir",
    "track_splitter": "track_splitter_output_dir",
}


def _build_card(card_name: str, parent: tk.Frame, state) -> None:
    """Build *card_name* through its real entry point.

    Only the converter takes an extra argument (the folder-browse callback its
    host window owns), so it is the single special case here.
    """
    import importlib

    card = importlib.import_module(f"master_driver.ui.cards.{card_name}_card")
    if card_name == "converter":
        card.build(parent, state, on_browse_output=lambda: None)
        return
    card.build(parent, state)


#: Card module -> the one guide section its small Guide link opens (Phase 6).
_GUIDE_LINK_CARDS: dict[str, str] = {
    "album_art_normalizer": "album_art_normalizer.overview",
    "album_genre": "album_genre_tagger.overview",
    "artwork": "artwork_extractor.what_gets_written",
    "asx": "asx_extractor.setup.recursive",
    "audio_joiner": "audio_joiner.overview",
    "cd_ripper": "cd_ripper.overview",
    "cue_sheet": "cue_sheet.overview",
    "file_reorganizer": "file_reorganizer.overview",
    "fingerprinter": "audio_fingerprinter.overview",
    "genre_sync": "genre_sync.setup.rules",
    "library_stats": "library_stats.overview",
    "lyrics_manager": "lyrics_manager.overview",
    "pitch_time": "pitch_time.overview",
    "spectral_repair": "spectral_repair.overview",
    "spectral_viewer": "spectral_viewer.overview",
    "tag_editor": "tag_editor.overview",
    "tag_field_updater": "tag_field_updater.overview",
    "track_splitter": "track_splitter.overview",
    "undo_tag_edits": "undo_tag_edits.overview",
    # Changed in 3.6.0: the Waveform Editor card's guide link (WP-1).
    "waveform_editor": "waveform_editor.overview",
}


class TestCardGuideLinks:
    """Changed in 3.5.1: a card's description becomes one small Guide link."""

    @pytest.mark.parametrize(
        ("card_name", "target_key"),
        sorted(_GUIDE_LINK_CARDS.items()),
        ids=sorted(_GUIDE_LINK_CARDS),
    )
    def test_each_card_has_one_guide_link_to_its_section(
        self, parent, root, card_name: str, target_key: str
    ) -> None:
        from audio_suite_shared.ui_common import GuideLink

        state = _make_state(root)
        if card_name == "undo_tag_edits":
            from master_driver.ui.cards import undo_tag_edits_card

            undo_tag_edits_card.build(parent, state, on_open=lambda: None)
        else:
            _build_card(card_name, parent, state)

        links = _find_widgets_by_class(parent, GuideLink)
        assert len(links) == 1, (card_name, [link.target_key for link in links])
        assert links[0].target_key == target_key
        assert str(links[0].cget("text")).startswith("Guide: ")


class TestCardLayoutContract:
    """The three layout rules hold for every shipped card."""

    @pytest.mark.parametrize(
        ("card_name", "var_attr"),
        sorted(_SCOPE_CARDS.items()),
        ids=sorted(_SCOPE_CARDS),
    )
    def test_the_scope_switch_is_the_bodys_first_line(
        self, parent, root, card_name: str, var_attr: str
    ) -> None:
        """A description or option never sits above *Include subfolders*.

        Asserting the pack order rather than the source order is what the user
        sees: the body's first packed child is the switch, so no caption, entry
        or slider can precede it however the card is written.
        """
        state = _make_state(root)
        _build_card(card_name, parent, state)
        scope = next(
            button
            for button in _find_checkbuttons(parent)
            if str(button.cget("text")) == "Include subfolders"
            and str(button.cget("variable")) == str(getattr(state, var_attr))
        )
        assert scope.master.winfo_children()[0] is scope, (
            f"{card_name}: {scope.master.winfo_children()[0].winfo_class()} is "
            "packed above the scope switch"
        )

    def test_a_slider_prints_its_value_above_and_its_range_beside(
        self, parent, root
    ) -> None:
        """The current value sits above the track; the accepted span to its right."""
        state = _make_state(root)
        _build_card("bpm", parent, state)
        scale = next(
            widget
            for widget in _find_widgets_by_class(parent, tk.Scale)
            if str(widget.cget("variable")) == str(state.bpm_duration)
        )

        track = scale.master
        block = track.master
        value = block.winfo_children()[0]
        # Changed in 3.3.1: the value above the track is a box the user can type
        # into, so a card's duration can be typed as well as dragged.
        assert isinstance(value, tk.Entry)
        assert value.get() == str(state.bpm_duration.get())

        beside = [
            str(child.cget("text"))
            for child in track.winfo_children()
            if isinstance(child, tk.Label)
        ]
        assert beside == ["10 to 300"]

    def test_bpm_range_uses_the_bounds_the_tool_validates(self, parent, root) -> None:
        """Each BPM thumb carries the standalone window's own validator bound."""
        from audio_suite_shared.constants import (
            BPM_DURATION_CEILING,
            BPM_MAX_CEILING,
            BPM_MAX_FLOOR,
            BPM_MIN_CEILING,
            BPM_MIN_FLOOR,
        )

        state = _make_state(root)
        _build_card("bpm", parent, state)
        scales = {
            str(widget.cget("variable")): widget
            for widget in _find_widgets_by_class(parent, tk.Scale)
        }
        low = scales[str(state.bpm_range_min)]
        high = scales[str(state.bpm_range_max)]
        assert float(low.cget("from")) == BPM_MIN_FLOOR
        assert float(low.cget("to")) == BPM_MIN_CEILING
        assert float(high.cget("from")) == BPM_MAX_FLOOR
        assert float(high.cget("to")) == BPM_MAX_CEILING
        duration = scales[str(state.bpm_duration)]
        assert float(duration.cget("to")) == BPM_DURATION_CEILING

    @pytest.mark.parametrize("card_name", sorted(_SLIDER_CARDS))
    def test_every_card_slider_is_the_same_width(
        self, parent, root, card_name: str
    ) -> None:
        """One track width, so a card's sliders line up with its neighbours'.

        Changed in 3.3.0: the ReplayGain card's LUFS slider was 220 px because
        it called the shared row directly while every other card slider was
        150 px; the card now goes through the card helper and every card
        slider, the workers rows and the two-thumb range pair included, reads
        the one constant.
        """
        from master_driver.ui.cards._card_base import _SLIDER_LENGTH

        state = _make_state(root)
        _build_card(card_name, parent, state)
        widths = {
            int(scale.cget("length"))
            for scale in _find_widgets_by_class(parent, tk.Scale)
        }
        assert widths == {_SLIDER_LENGTH}, (
            f"{card_name}: slider widths {sorted(widths)}, expected {_SLIDER_LENGTH}"
        )

    @pytest.mark.parametrize(
        ("card_name", "var_attr"),
        sorted(
            (card, var)
            for card, variables in _SLIDER_CARDS.items()
            for var in variables
        ),
    )
    def test_every_numeric_setting_is_a_slider(
        self, parent, root, card_name: str, var_attr: str
    ) -> None:
        """A numeric setting is a Scale bound to its variable, not an Entry."""
        state = _make_state(root)
        _build_card(card_name, parent, state)
        expected = str(getattr(state, var_attr))
        assert expected in _scale_variables(parent) or expected in (
            _slider_value_variables(parent)
        ), f"{card_name}: {var_attr} is not bound to a slider"
        assert expected not in _entry_variables(parent), (
            f"{card_name}: {var_attr} still has a typed entry"
        )

    @pytest.mark.parametrize(
        ("card_name", "var_attr"),
        sorted(_FOLDER_CARDS.items()),
        ids=sorted(_FOLDER_CARDS),
    )
    def test_every_output_directory_can_be_browsed(
        self, parent, root, tmp_path, card_name: str, var_attr: str
    ) -> None:
        """Browse writes the chosen folder into the card's state variable."""
        state = _make_state(root)
        _build_card(card_name, parent, state)
        chosen = tmp_path / f"{card_name}-out"
        chosen.mkdir()
        browse = next(
            button
            for button in _find_widgets_by_class(parent, tk.Button)
            if str(button.cget("text")) == "Browse"
        )
        with patch(
            "master_driver.ui.cards._card_base.filedialog.askdirectory",
            return_value=str(chosen),
        ) as ask:
            browse.invoke()
        assert getattr(state, var_attr).get() == str(chosen)
        assert str(ask.call_args.kwargs["title"]).startswith("Select")

    @pytest.mark.parametrize(
        ("card_name", "var_attr"),
        sorted(
            (card, var)
            for card, variables in _EXPORT_CARDS.items()
            for var in variables
        ),
    )
    def test_every_export_file_can_be_browsed(
        self, parent, root, tmp_path, card_name: str, var_attr: str
    ) -> None:
        """Browse opens a save dialog and writes the chosen path into the field."""
        state = _make_state(root)
        _build_card(card_name, parent, state)
        chosen = tmp_path / f"{var_attr}.out"
        entry = next(
            widget
            for widget in _find_widgets_by_class(parent, tk.Entry)
            if str(widget.cget("textvariable")) == str(getattr(state, var_attr))
        )
        browse = next(
            child
            for child in entry.master.winfo_children()
            if isinstance(child, tk.Button) and str(child.cget("text")) == "Browse"
        )
        with patch(
            "master_driver.ui.cards._card_base.filedialog.asksaveasfilename",
            return_value=str(chosen),
        ) as ask:
            browse.invoke()
        assert getattr(state, var_attr).get() == str(chosen)
        assert str(ask.call_args.kwargs["title"]).startswith("Export")

    def test_the_converter_browse_button_calls_its_host_callback(
        self, parent, root
    ) -> None:
        """The converter's dialog belongs to its window; the card wires it."""
        import importlib

        state = _make_state(root)
        clicked = {"count": 0}
        card = importlib.import_module("master_driver.ui.cards.converter_card")
        card.build(
            parent,
            state,
            on_browse_output=lambda: clicked.__setitem__("count", clicked["count"] + 1),
        )
        browse = next(
            button
            for button in _find_widgets_by_class(parent, tk.Button)
            if str(button.cget("text")) == "Browse"
        )
        browse.invoke()
        assert clicked["count"] == 1


class TestSpectralViewerCard:
    """The Spectral Viewer card carries the window's typed fields."""

    def test_the_slider_bounds_are_the_parser_bounds(
        self, parent, root, _import
    ) -> None:
        """Changed in 3.4.0: FFT and dB bounds come from the tool."""
        from spectral_viewer.utils.cli_args import (
            MAX_DB_RANGE,
            MAX_N_FFT,
            MIN_DB_RANGE,
            MIN_N_FFT,
        )

        state = _make_state(root)
        _import.build(parent, state)
        scales = _find_widgets_by_class(parent, tk.Scale)
        bounds = {
            (float(scale.cget("from")), float(scale.cget("to"))) for scale in scales
        }
        assert (float(MIN_N_FFT), float(MAX_N_FFT)) in bounds
        assert (float(MIN_DB_RANGE), float(MAX_DB_RANGE)) in bounds

    def test_typed_fields_show_the_tool_reason(self, parent, root, _import) -> None:
        """Changed in 3.4.0: bad typed values show the viewer's own reason."""
        from spectral_viewer.core.spectrogram import MAX_ANALYSIS_SECONDS

        state = _make_state(root)
        _import.build(parent, state)
        messages = [
            label
            for label in _find_labels(parent)
            if str(label.cget("fg")) == styles.COLOR_ERROR
        ]
        assert len(messages) == 1
        message = messages[0]
        assert str(message.cget("text")) == ""

        state.spectral_start_s.set("-1")
        assert str(message.cget("text")) == "Start must be 0 or greater."

        state.spectral_start_s.set("0")
        state.spectral_end_s.set("5")
        state.spectral_start_s.set("5")
        assert str(message.cget("text")) == "End must be later than start."

        state.spectral_start_s.set("0")
        state.spectral_end_s.set(str(MAX_ANALYSIS_SECONDS + 1))
        assert str(message.cget("text")) == (
            f"End must be {MAX_ANALYSIS_SECONDS} seconds or less."
        )

        state.spectral_end_s.set("0")
        state.spectral_max_freq.set("-10")
        assert str(message.cget("text")) == "Max frequency must be 0 or greater."

        state.spectral_max_freq.set("0")
        assert str(message.cget("text")) == ""

    @staticmethod
    @pytest.fixture()
    def _import():
        from master_driver.ui.cards import spectral_viewer_card

        return spectral_viewer_card

    def test_the_time_window_and_ceiling_are_wired(self, parent, root, _import):
        """Changed in 3.4.0: the card has the window's Time window and Max
        frequency fields, so a batch renders the slice the card shows."""
        state = _make_state(root)
        _import.build(parent, state)

        variables = {str(entry.cget("textvariable")) for entry in _find_entries(parent)}

        assert str(state.spectral_start_s) in variables
        assert str(state.spectral_end_s) in variables
        assert str(state.spectral_max_freq) in variables


class TestDependencyOrderCards:
    """Dependency order: a field another field depends on comes first (D43)."""

    @staticmethod
    def _texts(widget) -> list[str]:
        """Collect widget texts in visible layout order."""
        found: list[str] = []
        try:
            text = str(widget.cget("text")).strip()
        except tk.TclError:
            text = ""
        if text:
            found.append(text)
        packed = list(widget.pack_slaves())
        gridded = list(widget.grid_slaves())
        gridded.sort(
            key=lambda child: (
                int(child.grid_info().get("row", 0)),
                int(child.grid_info().get("column", 0)),
            )
        )
        managed = packed + gridded
        if managed:
            unmanaged = [
                child for child in widget.winfo_children() if child not in managed
            ]
            children = managed + unmanaged
        else:
            children = list(widget.winfo_children())
        for child in children:
            found.extend(TestDependencyOrderCards._texts(child))
        return found

    @staticmethod
    def _index_starting(texts: list[str], prefix: str) -> int:
        for index, text in enumerate(texts):
            if text.startswith(prefix):
                return index
        raise AssertionError(f"no widget starts with {prefix!r} in {texts!r}")

    @staticmethod
    def _assert_order(texts: list[str], *markers: str) -> None:
        positions = []
        for marker in markers:
            if marker in texts:
                positions.append(texts.index(marker))
            else:
                positions.append(
                    TestDependencyOrderCards._index_starting(texts, marker)
                )
        assert positions == sorted(positions), f"{markers!r} are out of order"

    def test_converter_overrides_precede_the_encode_settings(self, parent, root):
        from master_driver.ui.cards import converter_card

        state = _make_state(root)
        converter_card.build(parent, state, on_browse_output=lambda: None)
        texts = self._texts(parent)

        self._assert_order(
            texts,
            "Output Directory:",
            "Output Format:",
            "If Output Exists:",
            "Quality Preset:",
        )
        self._assert_order(
            texts, "Stream copy (remux, no re-encode)", "Quality Preset:"
        )
        self._assert_order(texts, "Rate Mode:", "Bitrate (kbps):")
        self._assert_order(texts, "Sample Rate:", "Resampler:")
        self._assert_order(
            texts,
            "Delete original files after successful conversion",
            "Normalize MP3 output to target loudness",
            "Target Loudness (LUFS):",
            "Apply TPDF dither when reducing bit depth",
        )

    def test_duplicate_finder_exact_matching_precedes_similarity(self, parent, root):
        from master_driver.ui.cards import duplicate_finder_card

        state = _make_state(root)
        duplicate_finder_card.build(parent, state)
        texts = self._texts(parent)

        self._assert_order(
            texts, "Exact matching:", "Similarity threshold:", "On duplicate:"
        )

    def test_fingerprinter_path_and_api_key_mirror_the_window(self, parent, root):
        from master_driver.ui.cards import fingerprinter_card

        state = _make_state(root)
        fingerprinter_card.build(parent, state)
        texts = self._texts(parent)

        self._assert_order(
            texts,
            "fpcalc Binary (auto-detected if empty):",
            "Look up tracks in the AcoustID database",
            "AcoustID API Key:",
            "Write AcoustID tags to matched files",
            "Also write MusicBrainz identifiers (track / artist / album) on a match",
            "MBID Region:",
            "Query MusicBrainz directly",
            "Also write the retrieved ISRCs",
            "Submit the files' own ISRCs to MusicBrainz",
            "MusicBrainz Token (OAuth, scope submit_isrc):",
            "Album Match",
            "Min Score:",
            "Max Length (sec):",
        )

    def test_audio_joiner_output_file_precedes_gap_and_crossfade(self, parent, root):
        from master_driver.ui.cards import audio_joiner_card

        state = _make_state(root)
        audio_joiner_card.build(parent, state)
        texts = self._texts(parent)

        self._assert_order(
            texts,
            "Segments:",
            "Output file (optional):",
            "Gap (ms):",
            "Crossfade (ms):",
            "Stream-copy when every segment already matches the first file",
        )

    def test_audio_joiner_editor_edits_the_shared_order(
        self, parent, root, tmp_path, monkeypatch
    ):
        import tkinter as tk

        from audio_joiner.utils import config as joiner_config
        from audio_suite_shared import suite_config
        from master_driver.ui.cards import audio_joiner_card

        config_file = tmp_path / "test_config.json"
        monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
        monkeypatch.setattr(
            suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
        )
        suite_config._invalidate_cache()
        try:
            for name in ("a.wav", "b.wav"):
                (tmp_path / name).write_bytes(b"")
            state = _make_state(root)
            state.dir_path = tk.StringVar(root, value=str(tmp_path))
            audio_joiner_card.build(parent, state)

            def _walk(widget):
                for child in widget.winfo_children():
                    yield child
                    yield from _walk(child)

            listbox = next(w for w in _walk(parent) if isinstance(w, tk.Listbox))
            buttons = {
                str(w.cget("text")): w
                for w in _walk(parent)
                if isinstance(w, tk.Button)
            }
            assert [listbox.get(i) for i in range(listbox.size())] == [
                "a.wav",
                "b.wav",
            ]

            listbox.selection_set(0)
            buttons["Move down"].invoke()

            assert state.audio_joiner_order.get() == "b.wav,a.wav"
            assert [listbox.get(i) for i in range(listbox.size())] == [
                "b.wav",
                "a.wav",
            ]
            assert joiner_config.load_order() == "b.wav,a.wav"

            (tmp_path / "c.wav").write_bytes(b"")
            buttons["Reload"].invoke()
            assert [listbox.get(i) for i in range(listbox.size())] == [
                "b.wav",
                "a.wav",
                "c.wav",
            ]
            assert state.audio_joiner_order.get() == "b.wav,a.wav,c.wav"
            assert joiner_config.load_order() == "b.wav,a.wav,c.wav"

            writes = []
            state.audio_joiner_order.trace_add(
                "write", lambda *_args: writes.append(True)
            )
            buttons["Reload"].invoke()
            assert writes == []

            state.dir_path.set(str(tmp_path / "missing"))
            buttons["Reload"].invoke()
            assert listbox.size() == 0
            assert state.audio_joiner_order.get() == "b.wav,a.wav,c.wav"
            assert joiner_config.load_order() == "b.wav,a.wav,c.wav"
            assert writes == []
        finally:
            suite_config._invalidate_cache()

    def test_tag_field_updater_saved_group_precedes_fields_it_fills(self, parent, root):
        from master_driver.ui.cards import tag_field_updater_card

        state = _make_state(root)
        tag_field_updater_card.build(parent, state)
        texts = self._texts(parent)

        self._assert_order(
            texts,
            "Rule template:",
            "Saved group:",
            "Tag from filenames",
            "Filename patterns:",
            "Only fill blank tags",
            "Filename parses and rule templates start in Dry Run",
        )

    def test_stem_separator_two_stems_and_output_options_come_first(self, parent, root):
        from master_driver.ui.cards import stem_separator_card

        state = _make_state(root)
        stem_separator_card.build(parent, state)
        texts = self._texts(parent)

        self._assert_order(
            texts, "Stem output folder:", "Format:", "Bit depth:", "Sample rate:"
        )
        self._assert_order(texts, "Sample rate:", "Demucs model:", "Device:")
        self._assert_order(
            texts,
            "Two stems: vocals and instrumental",
            "Vocals",
            "Drums",
            "Bass",
            "Other",
            "Guitar",
            "Piano",
            "Also write the mix",
        )

    def test_restoration_stages_precede_mode(self, parent, root):
        from master_driver.ui.cards import restoration_card

        state = _make_state(root)
        restoration_card.build(parent, state)
        texts = self._texts(parent)

        self._assert_order(texts, "Stages:", "Mode:")
        assert "Stages (optional):" not in texts
        assert "Repair mode:" not in texts

    def test_pitch_time_mode_precedes_both_sliders(self, parent, root):
        from master_driver.ui.cards import pitch_time_card

        state = _make_state(root)
        pitch_time_card.build(parent, state)
        texts = self._texts(parent)

        self._assert_order(
            texts,
            "Change:",
            "Tempo",
            "Pitch",
            "Tempo rate (factor):",
            "Pitch shift (semitones):",
        )
        assert "Tempo (rate)" not in texts
        assert "Pitch (semitones)" not in texts

    def test_library_stats_camelot_follows_export_rows(self, parent, root):
        from master_driver.ui.cards import library_stats_card

        state = _make_state(root)
        library_stats_card.build(parent, state)
        texts = self._texts(parent)

        self._assert_order(
            texts,
            "Scan Mode:",
            "Export CSV (optional):",
            "Export HTML (optional):",
            "Camelot column",
        )
        assert "Camelot column in the CSV export" not in texts

    def test_track_splitter_output_folder_leads_the_body(self, parent, root):
        from master_driver.ui.cards import track_splitter_card

        state = _make_state(root)
        track_splitter_card.build(parent, state)
        texts = self._texts(parent)

        self._assert_order(
            texts,
            "Tracks go to:",
            "Minimum silence (ms):",
            "Naming pattern:",
            "Write a CUE sheet describing the source's track starts",
        )

    def test_waveform_editor_in_place_precedes_output_fields(self, parent, root):
        from master_driver.ui.cards import waveform_editor_card

        state = _make_state(root)
        waveform_editor_card.build(parent, state)
        texts = self._texts(parent)

        self._assert_order(
            texts,
            "Edit script:",
            "Rewrite source files in place",
            "Output folder (optional):",
            "Output format:",
        )

    def test_spectral_viewer_order_mirrors_the_window(self, parent, root):
        from master_driver.ui.cards import spectral_viewer_card

        state = _make_state(root)
        spectral_viewer_card.build(parent, state)
        texts = self._texts(parent)

        self._assert_order(
            texts,
            "Export folder (optional):",
            "Time (s):",
            "Max frequency (Hz):",
            "Colour range (dB):",
            "FFT size (samples):",
            "Colour map:",
        )

    def test_cd_ripper_verification_and_read_dependencies_mirror_window(
        self, parent, root
    ):
        from master_driver.ui.cards import cd_ripper_card

        state = _make_state(root)
        cd_ripper_card.build(parent, state)
        texts = self._texts(parent)

        self._assert_order(
            texts,
            "Tracks:",
            "Output Directory:",
            "Output Format:",
            "Quality:",
            "Write CUE sheet alongside ripped tracks",
            "Verify Rips:",
            "Test and copy (verify all tracks first)",
            "Read Mode:",
            "Read Attempts (Paranoid only):",
        )
