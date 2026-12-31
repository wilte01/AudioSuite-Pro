"""One batch shell, locked against every tool that has adopted it.

PLAN_2026-11-03_2.4.3_structure.md WP-8 replaces eighteen hand-written window
composers with one ``SuiteApp``.  This module is the contract that migration
keeps: for every adopter it builds the *real* window (only the process edge —
bootstrap, CLI parsing, the restored last directory, the persisted settings —
is stubbed) and reads the widgets back, rather than asserting that a class
calls a builder.

What is locked, and why each one is not visible to another check:

* the notebook carries the tool's declared tabs, so a tool cannot quietly keep a
  private second shell beside the shared one;
* the Processing and Results tabs come from the shared builders, so a tool that
  hand-rolls its own progress/results wiring fails here;
* the shell publishes the Processing tab's panel, so a tool that adds a control
  of its own beside the shared ones parents it on that handle rather than on
  an accident of the builder's layout;
* the Help / View Log / Open Folder buttons actually reach the shell's helpers
  (invoked, not inspected through ``cget("command")``, which is a Tcl name);
* the run-controls strip still exposes Mode / Auto Start / Auto End, the
  documented controls the migration must not move or rename;
* the tool's title is shown once — a shell that adds its own title beside the
  Setup tab's would render the name twice;
* the shell receives the tool's manifest identity, so the window, log file and
  saved geometry stay the tool's own;
* a finished run writes the report View Log opens, read back from disk, so a
  tool that only remembers a path fails here;
* a shell-written report labels its handled count with the tool's own word, so
  a tool that never names a ``TAGGED_LABEL`` cannot ship the shell's fallback.

``MIGRATED`` is frozen.  A newly migrated tool must be added deliberately (the
plan migrates one tool per commit), and a tool that drifts back to its own
``_build_ui`` fails the last test instead of passing silently.

Each adopter may need its own *process edge* stubs, because the tools differ in
where they read it: the converter parses its launcher argv inside the
constructor, the reorganiser receives it as keyword arguments and reads its
persisted settings on construction.  Those stubs are named in ``_stub_edges``
and nowhere else, so a tool cannot opt out of an assertion by stubbing it.

Changed in 3.8.0: the ReplayGain launcher stub carries the tag mode (WP-11).
Changed in 2.4.3: initial version (WP-8); WP-8 order #2 adds the reorganiser.
Changed in 2.4.3: adds the run-report lock — the View Log defect fix's lesson is
that the pointer, not the file, is what a test usually asserts (D-16).
Changed in 2.9.0: the Stem Separator adopts the shell (C1 stage 2), so the table
is four tools and the separator gains a run-report drive.
Changed in 2.9.0: the Album Art Normalizer follows it in D8's wave 1, so the
table is five tools.
Changed in 2.9.0: the Metadata Scrubber closes that wave, so the table is six.
Changed in 2.9.0: wave 2 opens with the Album Art Sync, so the table is seven.
Changed in 2.9.0: the shell's ``processing_panel`` handle is locked, and the
synchroniser's Cancel button is read back as its child (C1 stage 2).
Changed in 2.9.0: Genre Sync follows in wave 2, so the table is eight and the
sync gains a run-report drive.
Changed in 2.9.0: Tempo Analyzer follows it in wave 2, so the table is nine and
the analyzer gains a run-report drive.
Changed in 2.9.0: ReplayGain Analyzer follows it in wave 2, so the table is ten
and the analyzer gains a run-report drive.
Changed in 2.9.0: BPM Analyzer follows it in wave 2, so the table is eleven and
the analyzer gains a run-report drive.
Changed in 2.9.0: Lyrics Manager follows it in wave 2, so the table is twelve
and the manager gains a run-report drive.
Changed in 2.9.0: ASX Playlist Extractor follows it in wave 2, so the table is
thirteen and the extractor gains a run-report drive.
Changed in 2.9.0: Mood Analysis Batch Tagger follows it in wave 2, so the table
is fourteen and the tagger gains a run-report drive through its engine.
Changed in 2.9.0: Audio Fingerprinter follows it in wave 2, so the table is
fifteen and the fingerprinter gains a run-report drive through its processor.
Changed in 2.9.0: Duplicate Finder opens wave 3, so the table is sixteen and
the finder gains a run-report drive through its completion handler.
Changed in 2.9.0: Tag Editor follows it in wave 3, so the table is seventeen
and the editor gains a run-report drive through its apply completion.
Changed in 2.9.0: Tag Field Updater closes wave 3's grid pair, so the table is
eighteen and the updater gains a run-report drive through its scan completion.
Changed in 2.9.0: locks ``TAGGED_LABEL`` in the report each shell writer
produces, through the same completion drive (D33).
Changed in 2.9.0: Restoration follows last in wave 3, so the table is
nineteen, the declipper gains a report drive, and its report's label is
locked (C1 stage 2, D34).
Changed in 2.9.0: Album Genre Tagger opens stage 3, so the table is twenty,
the consolidator gains a report drive through its completion handler, and the
label its own writer prints is locked in the same drive (C1 stage 3, D50).
Changed in 2.9.0: Audio Refinery follows it, so the table is twenty-one and the
refinery gains a report drive through its completion handler (C1 stage 3).
Changed in 2.9.0: Mood Analyzer closes stage 3, so the table is twenty-three and
the analyzer gains a report drive, its skipped word and its run note (C1 stage 3,
D54).


Changed in 2.9.0: the module destroys the window it builds. ``SuiteApp``
parents exactly two widgets on the root - the Help bar and the notebook that
owns the three tab frames - so ``_destroy_window`` tears those down and the
declaration a leftover used to need is gone.

Changed in 3.2.0: the retired window leaves the migrated table and its stubs (REC-5).
Changed in 3.7.0: the Stem Separator's process-edge stub carries the new
``two_stem``, ``output_format``, ``bit_depth`` and ``sample_rate`` attributes
(WP-6).
Changed in 4.1.0: the Stem Separator stub returns given-flag markers and stubs
its shared preference loaders, so the contract window never reads or saves the
developer's settings (W4-5).
Changed in 3.5.1: the writing-window sweep parses the source with ``ast``, so a
comment or a string that names the confirmation cannot pass it.
"""

from __future__ import annotations

import ast
import tkinter as tk
from collections.abc import Callable, Iterator
from pathlib import Path
from queue import SimpleQueue
from tkinter import ttk
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from album_art_normalizer import app as art_normalizer_app
from album_art_normalizer.app import ArtNormalizerApp
from album_art_sync import app as album_art_sync_app
from album_art_sync.app import AudioSuiteV6
from album_genre_tagger import app as album_genre_tagger_app
from album_genre_tagger.app import GenreConsolidatorApp
from album_genre_tagger.utils.cli_args import GenreTaggerArgs
from asx_extractor.app import ASXExtractorTool
from audio_fingerprinter import app as fingerprinter_app
from audio_fingerprinter.app import FingerprinterApp
from audio_fingerprinter.core import file_processor as fingerprint_processor
from audio_fingerprinter.core.models import (
    FingerprintFileResult,
    FingerprintParams,
    FingerprintStatus,
)
from audio_fingerprinter.utils.cli_args import FingerprintArgs
from audio_refinery import app as audio_refinery_app
from audio_refinery.app import AudioRefineryApp
from audio_refinery.core.models import StageConfig as RefineryStageConfig
from audio_refinery.utils.cli_args import RefineryArgs
from audio_suite_shared import suite_app
from audio_suite_shared.cli_dataclasses import LyricsArgs
from bpm_analyzer import app as bpm_analyzer_app
from bpm_analyzer.app import BPMAnalyzerApp
from duplicate_finder.core.disposition import DEFAULT_DISPOSITION
from duplicate_finder.ui import app as duplicate_finder_app
from duplicate_finder.ui.app import DuplicateFinderApp
from duplicate_finder.utils.cli_args import DuplicateFinderArgs
from file_reorganizer import app as reorganizer_app
from file_reorganizer.app import FileReorganizerApp
from file_reorganizer.core.engine import ReorganizerStats
from genre_sync import app as genre_sync_app
from genre_sync.app import GenreSetterApp
from key_detector import app as key_detector_app
from key_detector.app import KeyDetectorApp
from key_detector.utils.cli_args import KeyDetectorArgs
from library_stats import app as library_stats_app
from library_stats.app import LibraryStatsApp
from library_stats.core.file_processor import StatsReport
from lyrics_manager import app as lyrics_manager_app
from lyrics_manager.app import LyricsManagerApp
from metadata_scrubber import app as metadata_scrubber_app
from metadata_scrubber.app import MetadataScrubberApp
from mood_analyzer import app as mood_analyzer_app
from mood_analyzer.app import MoodAnalyzerApp
from mood_analyzer.utils.cli_args import MoodAnalyzerArgs
from music_format_converter import app as converter_app
from music_format_converter.app import MusicFormatConverterApp
from music_format_converter.utils.cli_args import ConverterArgs
from replaygain_analyzer import app as replaygain_analyzer_app
from replaygain_analyzer.app import ReplayGainAnalyzerApp
from restoration.ui import app as restoration_app
from restoration.ui.app import RestorationApp
from restoration.utils.cli_args import RestorationArgs
from stem_separator import app as stem_separator_app
from stem_separator.app import StemSeparatorApp
from stem_separator.core.models import DEFAULT_MODEL
from tag_editor.ui import app as tag_editor_app
from tag_editor.ui.app import TagEditorApp
from tag_editor.utils.cli_args import TagEditorArgs
from tag_field_updater.ui import app as tag_field_updater_app
from tag_field_updater.ui.app import TagFieldUpdaterApp
from tag_field_updater.utils.cli_args import TagFieldUpdaterArgs
from tempo_analyzer import app as tempo_analyzer_app
from tempo_analyzer.app import TempoAnalyzerApp
from tests.tk_cleanup import destroy_tk_tree

#: The tools that have adopted the shared shell, in migration order.
MIGRATED: tuple[type[suite_app.SuiteApp], ...] = (
    MusicFormatConverterApp,
    FileReorganizerApp,
    LibraryStatsApp,
    StemSeparatorApp,
    ArtNormalizerApp,
    MetadataScrubberApp,
    AudioSuiteV6,
    GenreSetterApp,
    TempoAnalyzerApp,
    ReplayGainAnalyzerApp,
    BPMAnalyzerApp,
    LyricsManagerApp,
    ASXExtractorTool,
    FingerprinterApp,
    DuplicateFinderApp,
    TagEditorApp,
    TagFieldUpdaterApp,
    RestorationApp,
    GenreConsolidatorApp,
    AudioRefineryApp,
    KeyDetectorApp,
    MoodAnalyzerApp,
)
MIGRATED_NAMES: tuple[str, ...] = tuple(cls.__name__ for cls in MIGRATED)


def _stub_converter_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the converter's launcher parse."""
    monkeypatch.setattr(converter_app.cli_args, "parse", lambda: ConverterArgs())


def _stub_reorganizer_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the reorganiser's persisted settings (it reads them on construction)."""
    monkeypatch.setattr(
        reorganizer_app,
        "load_settings",
        lambda: {
            "dest_dir": "",
            "action": "copy",
            "specific_pattern": "specific",
            "various_pattern": "various",
        },
    )


def _stub_library_stats_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the dashboard's SQLite cache (it opens one on construction)."""
    cache = MagicMock()
    cache.completeness_history.return_value = []
    cache.row_count.return_value = 0
    monkeypatch.setattr(library_stats_app, "LibraryCache", lambda *a, **k: cache)


def _stub_stem_separator_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the separator's argv, its saved settings and the torch probe."""
    monkeypatch.setattr(
        stem_separator_app.cli_args,
        "parse",
        lambda: SimpleNamespace(
            folder_path=None,
            live_mode=None,
            auto_start=False,
            auto_end=False,
            output_dir="",
            model=DEFAULT_MODEL,
            stems=None,
            two_stem=False,
            output_format="wav",
            bit_depth="16",
            sample_rate="model",
            mix=False,
            device="auto",
            clear_logs=False,
            parallel_run=False,
            live_mode_given=False,
            output_dir_given=False,
            model_given=False,
            stems_given=False,
            two_stem_given=False,
            output_format_given=False,
            bit_depth_given=False,
            sample_rate_given=False,
            mix_given=False,
            device_given=False,
            recursive_given=False,
        ),
    )
    for loader, value in (
        ("load_recursive", False),
        ("load_output_dir", ""),
        ("load_format", "wav"),
        ("load_bit_depth", "16"),
        ("load_sample_rate", "model"),
        ("load_model", DEFAULT_MODEL),
        ("load_device", "auto"),
        ("load_two_stem", False),
        ("load_vocals", True),
        ("load_drums", True),
        ("load_bass", True),
        ("load_other", True),
        ("load_guitar", True),
        ("load_piano", True),
        ("load_mix", False),
    ):
        monkeypatch.setattr(
            stem_separator_app.prefs, loader, lambda _value=value: _value
        )
    # Changed in 3.4.0: the window builds its device caption through the shared
    # ``status_line``, so that is the seam the stub replaces.
    monkeypatch.setattr(
        stem_separator_app,
        "status_line",
        lambda _choice: "CPU \u2014 stubbed",
    )


def _stub_album_art_normalizer_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the normaliser's launcher argv (it parses inside the constructor)."""
    monkeypatch.setattr(
        art_normalizer_app.cli_args,
        "parse",
        lambda: SimpleNamespace(
            folder_path=None,
            live_mode=None,
            auto_start=False,
            auto_end=False,
            size="",
            clear_logs=False,
            parallel_run=False,
        ),
    )


def _stub_metadata_scrubber_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the scrubber's launcher argv (it parses inside the constructor)."""
    monkeypatch.setattr(
        metadata_scrubber_app.cli_args,
        "parse",
        lambda: SimpleNamespace(
            folder_path=None,
            live_mode=False,
            auto_start=False,
            auto_end=False,
            preserve_lyrics=True,
            preserve_album_artist=True,
            preserve_embedded_art=True,
            recursive=False,
            clear_logs=False,
            parallel_run=False,
        ),
    )


def _stub_album_art_sync_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the synchroniser's launcher argv and its saved album-art config."""
    monkeypatch.setattr(
        album_art_sync_app.cli_args,
        "parse",
        lambda: SimpleNamespace(
            folder_path=None,
            live_mode=False,
            auto_start=False,
            auto_end=False,
            clear_logs=False,
            parallel_run=False,
        ),
    )
    monkeypatch.setattr(album_art_sync_app, "load_config", lambda: {})


def _stub_genre_sync_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the sync's launcher argv (it parses inside the constructor)."""
    monkeypatch.setattr(
        genre_sync_app.cli_args,
        "parse",
        lambda: SimpleNamespace(
            folder_path=None,
            live_mode=False,
            auto_start=False,
            auto_end=False,
            clear_logs=False,
            parallel_run=False,
        ),
    )


def _stub_tempo_analyzer_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the analyzer's launcher argv and its saved tempo scheme."""
    monkeypatch.setattr(
        tempo_analyzer_app.cli_args,
        "parse",
        lambda: SimpleNamespace(
            folder_path=None,
            live_mode=False,
            auto_start=False,
            auto_end=False,
            clear_logs=False,
            parallel_run=False,
            scheme=None,
        ),
    )
    monkeypatch.setattr(
        tempo_analyzer_app.suite_config, "load_value", lambda *a, **k: ""
    )


def _stub_replaygain_analyzer_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the analyzer's launcher argv (it parses inside the constructor)."""
    monkeypatch.setattr(
        replaygain_analyzer_app.cli_args,
        "parse",
        lambda: SimpleNamespace(
            folder_path=None,
            live_mode=False,
            auto_start=False,
            auto_end=False,
            clear_logs=False,
            parallel_run=False,
            target_lufs=-16.0,
            apply_lossless_gain=False,
            recursive=False,
            tag_mode="auto",
        ),
    )


def _stub_bpm_analyzer_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the analyzer's launcher argv (it parses inside the constructor)."""
    monkeypatch.setattr(
        bpm_analyzer_app.cli_args,
        "parse",
        lambda: SimpleNamespace(
            folder_path=None,
            live_mode=False,
            auto_start=False,
            auto_end=False,
            clear_logs=False,
            parallel_run=False,
            bpm_min=75,
            bpm_max=175,
            duration=30,
            parallel_mode=False,
            max_workers=2,
        ),
    )


def _stub_lyrics_manager_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the manager's launcher parse (it runs inside the constructor)."""
    monkeypatch.setattr(lyrics_manager_app.cli_args, "parse", lambda: LyricsArgs())


def _stub_fingerprinter_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the fingerprinter's launcher parse (it runs in the constructor)."""
    monkeypatch.setattr(fingerprinter_app.cli_args, "parse", lambda: FingerprintArgs())


def _stub_duplicate_finder_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the finder's launcher parse (it runs inside the constructor)."""
    monkeypatch.setattr(
        duplicate_finder_app.cli_args, "parse", lambda: DuplicateFinderArgs()
    )


def _stub_tag_editor_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the editor's launcher parse (it runs inside the constructor)."""
    monkeypatch.setattr(tag_editor_app.cli_args, "parse", lambda: TagEditorArgs())


def _stub_tag_field_updater_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the updater's launcher parse (it runs inside the constructor)."""
    monkeypatch.setattr(
        tag_field_updater_app.cli_args, "parse", lambda: TagFieldUpdaterArgs()
    )


def _stub_restoration_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the declipper's launcher parse (it runs in the constructor)."""
    monkeypatch.setattr(restoration_app.cli_args, "parse", lambda: RestorationArgs())


def _stub_album_genre_tagger_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the tagger's launcher parse (it runs in the constructor)."""
    monkeypatch.setattr(
        album_genre_tagger_app.cli_args, "parse", lambda: GenreTaggerArgs()
    )


def _stub_audio_refinery_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the refinery's launcher parse and its persisted stage settings."""
    monkeypatch.setattr(audio_refinery_app, "parse_cli", lambda: RefineryArgs())
    monkeypatch.setattr(
        audio_refinery_app, "load_settings", lambda: RefineryStageConfig()
    )


def _stub_key_detector_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the scan tool's launcher handshake and its persisted settings."""
    monkeypatch.setattr(key_detector_app, "parse_cli", lambda: KeyDetectorArgs())
    monkeypatch.setattr(key_detector_app, "was_launched_from_driver", lambda: False)
    monkeypatch.setattr(
        key_detector_app.suite_config,
        "load_value",
        lambda _key, default: default,
    )
    monkeypatch.setattr(key_detector_app.suite_config, "list_presets", lambda _tool: [])


def _stub_mood_analyzer_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the analyzer's launcher handshake and its persisted settings."""
    monkeypatch.setattr(mood_analyzer_app, "parse_cli", lambda: MoodAnalyzerArgs())
    monkeypatch.setattr(mood_analyzer_app, "was_launched_from_driver", lambda: False)
    monkeypatch.setattr(
        mood_analyzer_app.suite_config,
        "load_value",
        lambda _key, default: default,
    )
    monkeypatch.setattr(
        mood_analyzer_app.suite_config, "list_presets", lambda _tool: []
    )


#: Process-edge stubs per adopter; a tool with none still gets the shared ones.
_STUB_EDGES: dict[type[suite_app.SuiteApp], Callable[[pytest.MonkeyPatch], None]] = {
    MusicFormatConverterApp: _stub_converter_edges,
    FileReorganizerApp: _stub_reorganizer_edges,
    LibraryStatsApp: _stub_library_stats_edges,
    StemSeparatorApp: _stub_stem_separator_edges,
    ArtNormalizerApp: _stub_album_art_normalizer_edges,
    MetadataScrubberApp: _stub_metadata_scrubber_edges,
    AudioSuiteV6: _stub_album_art_sync_edges,
    GenreSetterApp: _stub_genre_sync_edges,
    TempoAnalyzerApp: _stub_tempo_analyzer_edges,
    ReplayGainAnalyzerApp: _stub_replaygain_analyzer_edges,
    BPMAnalyzerApp: _stub_bpm_analyzer_edges,
    LyricsManagerApp: _stub_lyrics_manager_edges,
    FingerprinterApp: _stub_fingerprinter_edges,
    DuplicateFinderApp: _stub_duplicate_finder_edges,
    TagEditorApp: _stub_tag_editor_edges,
    TagFieldUpdaterApp: _stub_tag_field_updater_edges,
    RestorationApp: _stub_restoration_edges,
    GenreConsolidatorApp: _stub_album_genre_tagger_edges,
    AudioRefineryApp: _stub_audio_refinery_edges,
    KeyDetectorApp: _stub_key_detector_edges,
    MoodAnalyzerApp: _stub_mood_analyzer_edges,
}


def _complete_converter_run(app: MusicFormatConverterApp, tmp_path: Path) -> None:
    """Drive the converter's completion: it serialises the report there."""
    app._log_path = str(tmp_path / "conversion_live_log_mp3.txt")
    app._on_complete(
        header=["MUSIC FORMAT CONVERSION REPORT\n", "=" * 60 + "\n"],
        delete=False,
        total=1,
        processed=1,
        converted=1,
        skipped=0,
        errors=0,
        duration_secs=1.0,
        log_entries=["song.mp3 -> song.flac\n"],
        output_dir=str(tmp_path),
    )


def _complete_reorganizer_run(app: FileReorganizerApp, tmp_path: Path) -> None:
    """Drive the reorganiser's completion through ``_finish``."""
    app._log_path = str(tmp_path / "reorganizer_sync_log.txt")
    app._log_entries = ["Artist/Album/01 a.mp3\n"]
    app.stats = ReorganizerStats(files_scanned=1, files_processed=1)
    app._finish()


def _complete_library_stats_run(app: LibraryStatsApp, tmp_path: Path) -> None:
    """Drive the dashboard's report pair: name it at run start, write it at end."""
    app._begin_run(str(tmp_path))
    app._report = StatsReport(
        scan_path=str(tmp_path), total_files=1, total_albums=1, total_artists=1
    )
    app._write_run_log()


def _complete_stem_separator_run(app: StemSeparatorApp, tmp_path: Path) -> None:
    """Drive the separator's completion: it serialises the report there."""
    app._on_complete(
        total=1,
        processed=1,
        separated=1,
        files_written=4,
        skipped=0,
        errors=0,
        duration_secs=1.0,
        log_entries=["[SEPARATED] song.wav\n"],
        output_dir=str(tmp_path),
        device="CPU",
    )
    # The report is written before the render is scheduled; run it now so the
    # queued widget update lands while the fixture's frames are alive.
    app.root.update()


def _complete_album_art_normalizer_run(app: ArtNormalizerApp, tmp_path: Path) -> None:
    """Drive the normaliser's completion: it serialises the report there."""
    app._dir_path = str(tmp_path)
    app._log_entries = ["=== Session started ===\n", "[OK] a.wav\n"]
    app._on_complete(
        total=1,
        processed=1,
        skipped=0,
        errors=0,
        duration_secs=1.0,
        log_entries=["[OK] a.wav\n"],
    )
    # The report is written before the render is scheduled; run it now so the
    # queued widget update lands while the fixture's frames are alive.
    app.root.update()


def _complete_metadata_scrubber_run(app: MetadataScrubberApp, tmp_path: Path) -> None:
    """Drive the scrubber's completion: it serialises the report there."""
    app._dir_path = str(tmp_path)
    app._log_path = str(tmp_path / "metadata_dry_run_log.txt")
    app._on_complete(
        header=["METADATA SCRUBBING REPORT\n"],
        is_live=False,
        preserve_list=[],
        total=1,
        processed=1,
        skipped=0,
        errors=0,
        duration_secs=1.0,
        log_entries=["a.mp3: scrubbed\n"],
    )
    # The report is written before the render is scheduled; run it now so the
    # queued widget update lands while the fixture's frames are alive.
    app.root.update()


def _complete_album_art_sync_run(app: AudioSuiteV6, tmp_path: Path) -> None:
    """Drive the synchroniser's completion: it serialises the report there."""
    app._log_entries = ["--- SESSION START: DRY RUN ---\n", "Files: 1 audio file(s)\n"]
    app._write_run_report(
        folder=str(tmp_path),
        files=1,
        source="Fanart.tv",
        outcome="Sync Complete via Fanart.tv",
        duration_secs=1.0,
    )


def _complete_genre_sync_run(app: GenreSetterApp, tmp_path: Path) -> None:
    """Drive the sync's completion: it serialises the report there."""
    app._dir_path = str(tmp_path)
    app._log_path = str(tmp_path / "genre_dry_run_log.txt")
    app._on_complete(
        total=1,
        updated=1,
        skipped=0,
        no_genre=0,
        errors=0,
        duration_secs=1.0,
        log_updated=["a.mp3 | Would set: Rock (TITLE GENRE)\n"],
        log_skipped=[],
        log_no_genre=[],
        log_errors=[],
    )
    # The render is scheduled onto the Tk thread; run it now so the queued
    # widget writes land while the fixture's frames are alive.
    app.root.update()


def _complete_tempo_analyzer_run(app: TempoAnalyzerApp, tmp_path: Path) -> None:
    """Drive the analyzer's completion: it serialises the report there."""
    app._run_path = str(tmp_path)
    app._log_path = str(tmp_path / "tempo_dry_run_log.txt")
    app._on_complete(
        header=["TEMPO ANALYSIS REPORT\n"],
        total=1,
        processed=1,
        skipped=0,
        errors=0,
        duration_secs=1.0,
        log_entries=["a.mp3\n"],
    )
    # The render is scheduled onto the Tk thread; run it now so the queued
    # widget writes land while the fixture's frames are alive.
    app.root.update()


def _complete_replaygain_analyzer_run(
    app: ReplayGainAnalyzerApp, tmp_path: Path
) -> None:
    """Drive the analyzer's completion: it serialises the report there."""
    app._run_mode = "Dry Run"
    app._run_path = str(tmp_path)
    app._log_path = str(tmp_path / "replaygain_dry_run_log.txt")
    app._on_complete(
        header=["REPLAYGAIN ANALYSIS REPORT\n"],
        total=1,
        processed=1,
        skipped=0,
        errors=0,
        duration_secs=1.0,
        log_entries=["[DRY RUN] a.mp3\n"],
    )
    # The render is scheduled onto the Tk thread; run it now so the queued
    # widget writes land while the fixture's frames are alive.
    app.root.update()


def _complete_bpm_analyzer_run(app: BPMAnalyzerApp, tmp_path: Path) -> None:
    """Drive the analyzer's completion: it serialises the report there."""
    app._run_mode = "Dry Run"
    app._dir_path = str(tmp_path)
    app._log_path = str(tmp_path / "bpm_dry_run_log.txt")
    app._on_complete(
        header=["BPM ANALYSIS REPORT\n"],
        total=1,
        processed=1,
        skipped=0,
        errors=0,
        duration_secs=1.0,
        log_entries=["[DONE] a.mp3\n"],
        outside_range_files=[],
    )
    # The render is scheduled onto the Tk thread; run it now so the queued
    # widget writes land while the fixture's frames are alive.
    app.root.update()


def _complete_lyrics_manager_run(app: LyricsManagerApp, tmp_path: Path) -> None:
    """Drive the manager's completion: it serialises the report there."""
    app._run_mode = "Dry Run"
    app._dir_path = str(tmp_path)
    app._log_path = str(tmp_path / "lyrics_dry_run_log.txt")
    app._on_complete(
        header=["LYRIC LOOKUP REPORT\n"],
        total=1,
        processed=1,
        skipped=0,
        errors=0,
        duration_secs=1.0,
        log_entries=["[DRY RUN] a.mp3\n"],
    )
    # The render is scheduled onto the Tk thread; run it now so the queued
    # widget writes land while the fixture's frames are alive.
    app.root.update()


def _complete_asx_extractor_run(app: ASXExtractorTool, tmp_path: Path) -> None:
    """Drive the extractor's run: it writes ``Extraction_Log.txt`` there."""
    app._run_mode = "Dry Run"
    app._run(tmp_path, "Dry Run (Simulated)", False)
    # The ticks and the completion are scheduled onto the Tk thread; run them
    # now so the queued widget writes land while the fixture's frames are alive.
    app.root.update()


def _complete_fingerprinter_run(app: FingerprinterApp, tmp_path: Path) -> None:
    """Drive the real processor over one file: the window writes the report.

    The fingerprinter's report is the window's own, but the run reaches it
    through ``file_processor.run_fingerprinting``; the worker that would call
    fpcalc and AcoustID is the one seam stubbed, so the app, the processor and
    the completion seam are all the shipped ones.
    """
    (tmp_path / "track.mp3").write_bytes(b"x")
    app.folder_path.set(str(tmp_path))
    params = FingerprintParams(lookup_enabled=False, is_dry_run=True)

    def _fake_worker(job: Any) -> None:
        """Stand in for fpcalc + lookup: one outcome per file."""
        job.results.append(
            FingerprintFileResult(
                file_path=job.filename,
                filename=job.filename,
                status=FingerprintStatus.NO_MATCH,
                message="stubbed",
            )
        )
        job.on_progress(0, "[NO_MATCH]")

    # The run queues its widget writes for the poller ``start_processing``
    # starts; this drive enters at ``_run``, so it builds the queue itself.
    app._ui_updates = SimpleQueue()
    with (
        patch.object(fingerprint_processor, "resolve_fpcalc", return_value="fpcalc"),
        patch.object(fingerprint_processor, "_fingerprint_worker", _fake_worker),
    ):
        app._run(params, False)
    # The completion is queued for the Tk poller; drain it now.
    app._poll_ui_updates()


def _complete_duplicate_finder_run(app: DuplicateFinderApp, tmp_path: Path) -> None:
    """Drive the finder's completion: the window writes the scan report.

    ``_finish_run`` is the handler the scan is bound to and the report writer
    itself, so the drive hands it the payload the processor publishes and reads
    the report back.  The run's mode, disposition and folder are the snapshots
    ``start_processing`` takes on the Tk thread.
    """
    app._run_mode = duplicate_finder_app.DRY_RUN
    app._run_disposition = DEFAULT_DISPOSITION
    app._run_folder = str(tmp_path)
    app._log_path = str(tmp_path / duplicate_finder_app.RUN_REPORT_DRY_RUN)
    app._ui_updates = SimpleQueue()
    app._finish_run(
        header=["DUPLICATE REPORT\n"],
        total=1,
        processed=1,
        skipped=0,
        errors=0,
        duration_secs=1.0,
        log_entries=["[KEEP] a.mp3\n"],
        groups=1,
        exact_groups=0,
        duplicates=1,
        quarantined=0,
        deleted=0,
        stubbed=0,
    )
    # The completion is queued for the Tk poller; drain it now.
    app._poll_ui_updates()


def _complete_tag_editor_run(app: TagEditorApp, tmp_path: Path) -> None:
    """Drive the editor's apply completion: the window writes the report.

    ``_finish_apply`` is the handler the apply run is bound to and the report
    writer itself, so the drive hands it the payload the processor publishes
    and reads the report back.  The run's mode and folder are the snapshots
    ``_start_apply`` takes on the Tk thread.
    """
    app._run_mode = tag_editor_app.DRY_RUN
    app._run_folder = str(tmp_path)
    app._log_path = str(tmp_path / tag_editor_app.RUN_REPORT_DRY_RUN)
    app._pending_extra_entries = ()
    app._pending_extra_summary = ()
    app._pending_warnings = ()
    app._ui_updates = SimpleQueue()
    app._finish_apply(
        header=["TAG EDITOR REPORT\n"],
        total=1,
        processed=1,
        skipped=0,
        errors=0,
        duration_secs=1.0,
        log_entries=["[WOULD WRITE] a.mp3: title 'Old' -> 'New'\n"],
        results=[],
        changed=1,
        written=0,
    )
    # The completion is queued for the Tk poller; drain it now.
    app._poll_ui_updates()


def _complete_tag_field_updater_run(app: TagFieldUpdaterApp, tmp_path: Path) -> None:
    """Drive the updater's completion: the window writes the scan report.

    ``_finish_run`` is the handler the scan is bound to and the report writer
    itself, so the drive hands it the payload the processor publishes and reads
    the report back.  The run's mode and folder are the snapshots
    ``start_processing`` takes on the Tk thread.
    """
    app._run_mode = tag_field_updater_app.DRY_RUN
    app._run_folder = str(tmp_path)
    app._log_path = str(tmp_path / tag_field_updater_app.RUN_REPORT_DRY_RUN)
    app._ui_updates = SimpleQueue()
    app._finish_run(
        header=["TAG FIELD UPDATE REPORT\n"],
        total=1,
        processed=1,
        skipped=0,
        errors=0,
        duration_secs=1.0,
        log_entries=["[DRY RUN] a.mp3: TIT1 'A / B' -> 'A; B'\n"],
        updated=1,
        audio_files=1,
    )
    # The completion is queued for the Tk poller; drain it now.
    app._poll_ui_updates()


def _complete_restoration_run(app: RestorationApp, tmp_path: Path) -> None:
    """Drive the declipper's completion: the window writes the run report.

    ``_finish_run`` is the handler the batch is bound to and the report
    writer itself, so the drive hands it the payload the processor publishes
    and reads the report back.  The run's mode and folder are the snapshots
    ``start_processing`` takes on the Tk thread.
    """
    app._run_mode = restoration_app.DRY_RUN
    app._run_was_dry_run = True
    app._run_folder = str(tmp_path)
    app._log_path = str(tmp_path / restoration_app.RUN_REPORT_DRY_RUN)
    app._ui_updates = SimpleQueue()
    app._finish_run(
        header=["RESTORATION (DECLIP) REPORT\n"],
        total=1,
        succeeded=1,
        skipped=0,
        errors=0,
        duration_secs=1.0,
        log_entries=["[REPAIRED] a.flac\n"],
    )
    # The completion is queued for the Tk poller; drain it now.
    app._poll_ui_updates()


def _complete_album_genre_tagger_run(app: GenreConsolidatorApp, tmp_path: Path) -> None:
    """Drive the consolidation's completion: the window writes the report.

    ``_on_complete`` is the handler the analysis is bound to and the report
    writer itself, so the drive hands it the payload the consolidator
    publishes and drains the window's queue, which is what renders the
    Results tab.  The folder and the dry-run snapshot are the state
    ``start_processing`` takes on the Tk thread.
    """
    app._dir_path = str(tmp_path)
    app._is_dry_run = True
    app._log_path = str(tmp_path / album_genre_tagger_app.LOG_NAME)
    app._ui_updates = SimpleQueue()
    app._on_complete(
        total=1,
        files_with_genre=1,
        coverage_pct=100.0,
        unique_genres=["Rock"],
        album_genre_string="Rock",
        write_count=1,
        write_errors=0,
        read_errors=0,
        duration_secs=1.0,
        log_entries=["Total files: 1\n", "SUMMARY:\n"],
    )
    app._poll_ui_updates()


def _complete_audio_refinery_run(app: AudioRefineryApp, tmp_path: Path) -> None:
    """Drive the refinery's completion: the window writes ``refinery_log.txt``.

    ``_on_complete`` is the handler ``run_pipeline`` is bound to and the report
    writer itself, so the drive hands it the payload the pipeline publishes and
    drains the window's queue, which is what renders the Results tab.  The
    folder and the dry-run snapshot are the state ``start_processing`` sets.
    """
    app._log_path = str(tmp_path / "refinery_log.txt")
    app._out_dir = str(tmp_path)
    app._run_was_dry_run = True
    app._ui_updates = SimpleQueue()
    app._on_complete(
        total=1,
        processed=1,
        succeeded=1,
        skipped=0,
        errors=0,
        duration_secs=1.0,
        log_entries=["[DONE] a.wav\n"],
        album_rows=(),
    )
    # The completion is queued for the Tk poller; drain it now.
    app._poll_ui_updates()


def _complete_key_detector_run(app: KeyDetectorApp, tmp_path: Path) -> None:
    """Drive the detector's completion: the window writes ``key_dry_run_log.txt``.

    ``_on_complete`` is the handler ``run_analysis`` is bound to and the
    report writer itself, so the drive hands it the payload the processor
    publishes and drains the window's queue, which is what renders the
    Results tab.  The folder and the dry-run snapshot are the state
    ``start_processing`` takes on the Tk thread.
    """
    app._dir_path = str(tmp_path)
    app._is_dry_run = True
    app._log_path = str(tmp_path / "key_dry_run_log.txt")
    app._ui_updates = SimpleQueue()
    app._on_complete(
        header=["KEY DETECTION REPORT\n"],
        total=2,
        processed=2,
        skipped=1,
        errors=0,
        duration_secs=1.0,
        log_entries=["a.mp3 -> C\n"],
    )
    # The completion is queued for the Tk poller; drain it now.
    app._poll_ui_updates()


def _complete_mood_analyzer_run(app: MoodAnalyzerApp, tmp_path: Path) -> None:
    """Drive the analyzer's completion: it writes ``mood_dry_run_log.txt``.

    ``_on_complete`` records the run note, writes the report and queues the
    Results render for the shell's poller, which is drained here.  The folder
    and the dry-run snapshot are the state ``start_processing`` takes on the Tk
    thread.
    """
    app._dir_path = str(tmp_path)
    app._is_dry_run = True
    app._log_path = str(tmp_path / "mood_dry_run_log.txt")
    app._ui_updates = SimpleQueue()
    app._on_complete(
        header=["MOOD DETECTION REPORT\n"],
        total=2,
        processed=2,
        skipped=1,
        errors=0,
        duration_secs=1.0,
        log_entries=["a.mp3 -> Energetic;Bright\n"],
    )
    app._poll_ui_updates()


#: How each adopter reaches the report write at the end of a run.
_RUN_REPORTS: dict[type[suite_app.SuiteApp], Callable[[Any, Path], None]] = {
    MusicFormatConverterApp: _complete_converter_run,
    FileReorganizerApp: _complete_reorganizer_run,
    LibraryStatsApp: _complete_library_stats_run,
    StemSeparatorApp: _complete_stem_separator_run,
    ArtNormalizerApp: _complete_album_art_normalizer_run,
    MetadataScrubberApp: _complete_metadata_scrubber_run,
    AudioSuiteV6: _complete_album_art_sync_run,
    GenreSetterApp: _complete_genre_sync_run,
    TempoAnalyzerApp: _complete_tempo_analyzer_run,
    ReplayGainAnalyzerApp: _complete_replaygain_analyzer_run,
    BPMAnalyzerApp: _complete_bpm_analyzer_run,
    LyricsManagerApp: _complete_lyrics_manager_run,
    ASXExtractorTool: _complete_asx_extractor_run,
    FingerprinterApp: _complete_fingerprinter_run,
    DuplicateFinderApp: _complete_duplicate_finder_run,
    TagEditorApp: _complete_tag_editor_run,
    TagFieldUpdaterApp: _complete_tag_field_updater_run,
    RestorationApp: _complete_restoration_run,
    GenreConsolidatorApp: _complete_album_genre_tagger_run,
    AudioRefineryApp: _complete_audio_refinery_run,
    KeyDetectorApp: _complete_key_detector_run,
    MoodAnalyzerApp: _complete_mood_analyzer_run,
}

#: The label line each adopter that writes through
#: ``SuiteApp._write_run_report_standard`` must leave in its report.  The shell
#: falls back to ``Tagged``, so a tool that never names its own label would ship
#: that word with every other gate green.
SHELL_REPORT_LABELS: dict[type[suite_app.SuiteApp], str] = {
    DuplicateFinderApp: "Files scanned: 1",
    TagEditorApp: "Files changed: 1",
    TagFieldUpdaterApp: "Files read: 1",
    RestorationApp: "Repaired: 1",
    KeyDetectorApp: "Tagged/Analyzed: 1",
    MoodAnalyzerApp: "Tagged/Analyzed: 1",
}

#: The skipped word each adopter that writes through the shell's writer must
#: leave in its report.  A tool whose skips mean something else declares
#: ``SKIPPED_LABEL``; the shell's fallback is the plain ``Skipped``.
SHELL_SKIPPED_LABELS: dict[type[suite_app.SuiteApp], str] = {
    KeyDetectorApp: "Skipped (already tagged): 1",
    MoodAnalyzerApp: "Skipped (undecodable/silent): 1",
}


def _walk(widget: tk.Misc) -> Iterator[tk.Misc]:
    """Every widget at or under *widget*."""
    yield widget
    for child in widget.winfo_children():
        yield from _walk(child)


def _destroy_window(app: suite_app.SuiteApp) -> None:
    """Destroy every widget the shell built on the shared root.

    ``SuiteApp._build_ui`` parents the Help bar and the notebook on the root;
    the three tab frames live inside the notebook, so those two are the whole
    of what this test owns once the run's poller is stopped.

    Changed in 3.4.0: both trees are freed with ``destroy_tk_tree``. A plain
    ``destroy`` deletes each child's callback commands but not the ``after``
    timers they scheduled, and the Refinery tab's matplotlib canvas arms one as
    it is built - the root lock now refuses that as a dangling timer.
    """
    app._closing = True
    poll_id = getattr(app, "_poll_id", "")
    if poll_id:
        app.root.after_cancel(poll_id)
        app._poll_id = ""
    destroy_tk_tree(app.help_frame)
    destroy_tk_tree(app.notebook)


@pytest.fixture
def window(
    request: pytest.FixtureRequest,
    root: tk.Tk,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[SimpleNamespace]:
    """Build one migrated tool's window with only the process edge stubbed.

    The helpers the header buttons must reach are replaced with recorders
    *before* construction: the shell binds them while building, so patching
    afterwards would measure nothing.
    """
    cls: type[suite_app.SuiteApp] = request.param
    calls = {"help": 0, "log": 0, "folder": 0, "glossary": 0}
    bootstrapped: dict[str, Any] = {}

    def _bootstrap(
        the_root: tk.Tk,
        title: str,
        window_key: str,
        program_name: str,
        **_kwargs: Any,
    ) -> tuple[MagicMock, None]:
        bootstrapped.update(
            root=the_root,
            title=title,
            window_key=window_key,
            program_name=program_name,
        )
        return MagicMock(), None

    def _record(name: str) -> Any:
        def _recorded(_self: object) -> None:
            calls[name] += 1

        return _recorded

    monkeypatch.setattr(suite_app, "bootstrap_tool_app", _bootstrap)
    monkeypatch.setattr(cls, "_open_help", _record("help"))
    monkeypatch.setattr(cls, "_open_log", _record("log"))
    monkeypatch.setattr(cls, "_open_folder", _record("folder"))
    # Changed in 3.4.0: the shell's Glossary control binds this while building,
    # so it is recorded the same way the header buttons are.
    monkeypatch.setattr(cls, "_open_glossary_standard", _record("glossary"))
    # Both tools import the same module object, so one patch covers the pair.
    monkeypatch.setattr(reorganizer_app.suite_config, "load_last_directory", lambda: "")
    stub_edges = _STUB_EDGES.get(cls)
    if stub_edges is not None:
        stub_edges(monkeypatch)

    app = cls(root)
    try:
        yield SimpleNamespace(app=app, cls=cls, calls=calls, bootstrapped=bootstrapped)
    finally:
        _destroy_window(app)


@pytest.mark.parametrize("window", MIGRATED, ids=MIGRATED_NAMES, indirect=True)
def test_the_notebook_carries_the_tools_declared_tabs(
    window: SimpleNamespace,
) -> None:
    notebook: ttk.Notebook = window.app.notebook
    labels = tuple(
        str(notebook.tab(index, "text")) for index in range(len(notebook.tabs()))
    )
    assert labels == window.cls.tab_labels


@pytest.mark.parametrize("window", MIGRATED, ids=MIGRATED_NAMES, indirect=True)
def test_the_progress_and_results_tabs_are_the_shared_builders(
    window: SimpleNamespace,
) -> None:
    app = window.app
    assert isinstance(app.progress, ttk.Progressbar)
    assert isinstance(app.file_listbox, tk.Listbox)
    assert isinstance(app.summary_label, tk.Label)
    assert isinstance(app.time_label, tk.Label)
    assert str(app.completion_label.cget("text")) == window.cls.completion_text


@pytest.mark.parametrize("window", MIGRATED, ids=MIGRATED_NAMES, indirect=True)
def test_the_shell_publishes_the_panel_the_processing_widgets_live_in(
    window: SimpleNamespace,
) -> None:
    """A tool adds its own Processing-tab control to a documented parent.

    ``progress.master`` happens to be that frame today; a tool that reaches
    through the widget instead of the handle breaks silently the day the
    builder nests the bar one level deeper.
    """
    app = window.app
    assert isinstance(app.processing_panel, tk.Frame)
    assert app.processing_panel.master is app.processing_frame
    assert app.progress.master is app.processing_panel


@pytest.mark.parametrize("window", MIGRATED, ids=MIGRATED_NAMES, indirect=True)
def test_the_header_buttons_reach_the_shell_helpers(
    window: SimpleNamespace,
) -> None:
    buttons = {
        str(widget.cget("text")): widget
        for widget in _walk(window.app.root)
        if isinstance(widget, tk.Button)
    }
    for text in ("Help", "View Log", "Open Folder"):
        assert text in buttons, f"{window.cls.__name__} has no {text!r} button"
        buttons[text].invoke()
    assert window.calls == {
        "help": 1,
        "log": 1,
        "folder": 1,
        "glossary": 0,
    }


@pytest.mark.parametrize("window", MIGRATED, ids=MIGRATED_NAMES, indirect=True)
def test_the_glossary_button_opens_the_suite_glossary(
    window: SimpleNamespace,
) -> None:
    """Changed in 3.4.0: every shell window carries the glossary beside Help.

    The guides' pointer sentence sends a reader to Help > Glossary, so a shell
    without this control is a window that tells the reader where to look and
    then does not answer.
    """
    buttons = {
        str(widget.cget("text")): widget
        for widget in _walk(window.app.root)
        if isinstance(widget, tk.Button)
    }
    assert "Glossary" in buttons, f"{window.cls.__name__} has no 'Glossary' button"

    before = window.calls["glossary"]
    buttons["Glossary"].invoke()

    assert window.calls["glossary"] == before + 1


@pytest.mark.parametrize("window", MIGRATED, ids=MIGRATED_NAMES, indirect=True)
def test_the_run_controls_strip_exposes_mode_start_and_end(
    window: SimpleNamespace,
) -> None:
    panel = window.app.controls_panel
    assert panel is not None, "the Setup tab no longer embeds the run-controls strip"
    assert panel.mode_combo is not None
    assert panel.auto_start_btn is not None
    assert panel.auto_end_btn is not None


@pytest.mark.parametrize("window", MIGRATED, ids=MIGRATED_NAMES, indirect=True)
def test_the_tool_title_is_shown_once(window: SimpleNamespace) -> None:
    titles = [
        widget
        for widget in _walk(window.app.root)
        if isinstance(widget, tk.Label) and str(widget.cget("text")) == window.cls.title
    ]
    assert len(titles) == 1, (
        f"{window.cls.__name__} shows its title {len(titles)} times"
    )


@pytest.mark.parametrize("window", MIGRATED, ids=MIGRATED_NAMES, indirect=True)
def test_the_shell_is_given_the_tools_identity(window: SimpleNamespace) -> None:
    assert window.bootstrapped["root"] is window.app.root
    assert window.bootstrapped["title"] == window.cls.title
    assert window.bootstrapped["window_key"] == window.cls.window_key
    assert window.bootstrapped["program_name"] == window.cls.program_name


@pytest.mark.parametrize("window", MIGRATED, ids=MIGRATED_NAMES, indirect=True)
def test_a_finished_run_leaves_a_report_the_log_button_can_open(
    window: SimpleNamespace, tmp_path: Path
) -> None:
    """View Log must open a file the run wrote, never an empty pointer.

    The defect this locks: the reorganiser finished a live copy with
    ``_log_path`` empty, so the button answered "No log file available yet".
    The assertion is on the artefact, so a writer that only assigns fields
    fails, and so does a completion that writes to the diagnostic log instead.
    """
    drive = _RUN_REPORTS[window.cls]
    drive(window.app, tmp_path)

    report = Path(window.app._log_path)
    assert report.parent == tmp_path, "a run publishes its report in the run's folder"
    assert report.is_file(), f"{window.cls.__name__} finished without writing a report"
    assert "SUMMARY:" in report.read_text(encoding="utf-8")


def test_the_album_art_sync_cancel_button_rides_the_shell_panel(
    root: tk.Tk, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The one adopter with a control of its own on the Processing tab.

    Read back from the real window: the button is packed into the frame the
    shell published, so it sits with the shared widgets instead of on whatever
    parent the progress bar happened to have.
    """
    monkeypatch.setattr(
        suite_app, "bootstrap_tool_app", lambda *args, **kwargs: (MagicMock(), None)
    )
    monkeypatch.setattr(reorganizer_app.suite_config, "load_last_directory", lambda: "")
    _stub_album_art_sync_edges(monkeypatch)

    app = AudioSuiteV6(root)
    try:
        assert isinstance(app.cancel_btn, tk.Button)
        assert app.cancel_btn.master is app.processing_panel
        assert app.cancel_btn.winfo_manager() == "pack"
    finally:
        _destroy_window(app)


def test_every_migrated_tool_has_a_run_report_drive() -> None:
    """A newly migrated tool must add its completion drive deliberately."""
    assert set(_RUN_REPORTS) == set(MIGRATED)


@pytest.mark.parametrize(
    "window",
    SHELL_REPORT_LABELS,
    ids=[cls.__name__ for cls in SHELL_REPORT_LABELS],
    indirect=True,
)
def test_a_shell_written_report_labels_the_count_the_tool_counts(
    window: SimpleNamespace, tmp_path: Path
) -> None:
    """The report carries the tool's word, read from the file it wrote.

    ``_write_run_report_standard`` prints ``TAGGED_LABEL``; reading the line back
    out of the report proves the tool declared one instead of accepting the
    shell's fallback, which no other check can see.
    """
    drive = _RUN_REPORTS[window.cls]
    drive(window.app, tmp_path)

    report = Path(window.app._log_path).read_text(encoding="utf-8")

    assert SHELL_REPORT_LABELS[window.cls] in report, report


def test_every_shell_written_report_has_its_label_locked() -> None:
    """A fourth adopter of the shell's writer must name its own label."""
    assert set(SHELL_REPORT_LABELS) == {
        DuplicateFinderApp,
        TagEditorApp,
        TagFieldUpdaterApp,
        RestorationApp,
        KeyDetectorApp,
        MoodAnalyzerApp,
    }


@pytest.mark.parametrize(
    "window",
    SHELL_SKIPPED_LABELS,
    ids=[cls.__name__ for cls in SHELL_SKIPPED_LABELS],
    indirect=True,
)
def test_a_shell_written_report_labels_its_skipped_count(
    window: SimpleNamespace, tmp_path: Path
) -> None:
    """The report carries the tool's own word for a skip, read from the file.

    ``_write_run_report_standard`` prints ``SKIPPED_LABEL``; a tool whose
    skips mean something specific (Key Detector's are files already tagged)
    declares one, and reading the line back proves it reached the report
    rather than the shell's fallback.
    """
    drive = _RUN_REPORTS[window.cls]
    drive(window.app, tmp_path)

    report = Path(window.app._log_path).read_text(encoding="utf-8")

    assert SHELL_SKIPPED_LABELS[window.cls] in report, report


def test_every_shell_written_report_has_its_skipped_label_locked() -> None:
    """A tool that needs a skipped word declares it here, deliberately."""
    assert set(SHELL_SKIPPED_LABELS) == {KeyDetectorApp, MoodAnalyzerApp}


def test_the_migrated_table_is_frozen() -> None:
    """Only the tools the plan has migrated adopt the shell, and they keep it."""
    assert MIGRATED_NAMES == (
        "MusicFormatConverterApp",
        "FileReorganizerApp",
        "LibraryStatsApp",
        "StemSeparatorApp",
        "ArtNormalizerApp",
        "MetadataScrubberApp",
        "AudioSuiteV6",
        "GenreSetterApp",
        "TempoAnalyzerApp",
        "ReplayGainAnalyzerApp",
        "BPMAnalyzerApp",
        "LyricsManagerApp",
        "ASXExtractorTool",
        "FingerprinterApp",
        "DuplicateFinderApp",
        "TagEditorApp",
        "TagFieldUpdaterApp",
        "RestorationApp",
        "GenreConsolidatorApp",
        "AudioRefineryApp",
        "KeyDetectorApp",
        "MoodAnalyzerApp",
    )
    for cls in MIGRATED:
        assert issubclass(cls, suite_app.SuiteApp)
        assert "_build_setup_tab" in cls.__dict__, (
            f"{cls.__name__} declares no settings panel for the shell to host"
        )
        assert "_build_ui" not in cls.__dict__, (
            f"{cls.__name__} builds its own shell; the shared shell owns the notebook"
        )


def _calls_method(node: ast.AST, name: str) -> bool:
    """Return whether *node* holds a call to a method named *name*."""
    return any(
        isinstance(child, ast.Call)
        and isinstance(child.func, ast.Attribute)
        and child.func.attr == name
        for child in ast.walk(node)
    )


def _defines_function(source: str, name: str) -> bool:
    """Return whether *source* defines a function named *name*."""
    return any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
        for node in ast.walk(ast.parse(source))
    )


def _function_node(
    source: str, name: str
) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    """Return the first function named *name* in *source*, if any."""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
            node.name == name
        ):
            return node
    return None


class TestLiveWriteSweep:
    """The sweep must not be fooled by a mention in a comment or string."""

    def test_a_comment_or_string_mention_is_not_a_call(self) -> None:
        assert not _calls_method(
            ast.parse("# self._live_write_confirmed()\n"), "_live_write_confirmed"
        )
        assert not _calls_method(
            ast.parse("label = 'self._live_write_confirmed()'\n"),
            "_live_write_confirmed",
        )
        assert _calls_method(
            ast.parse("if not self._live_write_confirmed():\n    return\n"),
            "_live_write_confirmed",
        )

    def test_a_comment_mention_is_not_a_definition(self) -> None:
        assert not _defines_function(
            "# def start_processing(self): pass\n", "start_processing"
        )
        assert _defines_function(
            "class W:\n    def start_processing(self): pass\n", "start_processing"
        )


# Changed in 3.4.0: every writing window asks before a Live Update run writes.
# Changed in 3.5.1: the sweep parses the source with ast, not substrings.
def test_every_writing_window_asks_before_a_live_run() -> None:
    """Every tool with a Live Update mode calls the shared confirmation.

    Key Detector and Mood Analyzer inherit ``SuiteApp.start_processing``, which
    already asks; the rest own their start method and must call it themselves.
    """
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    writers = (
        "album_art_normalizer/app.py",
        "album_art_sync/app.py",
        "album_genre_tagger/app.py",
        "artwork_extractor/app.py",
        "asx_extractor/app.py",
        "audio_fingerprinter/app.py",
        "audio_joiner/app.py",
        "audio_refinery/app.py",
        "bpm_analyzer/app.py",
        "channel_tools/app.py",
        "cue_sheet/app.py",
        "duplicate_finder/ui/app.py",
        "file_reorganizer/app.py",
        "genre_sync/app.py",
        "lyrics_manager/app.py",
        "metadata_scrubber/app.py",
        "music_format_converter/app.py",
        "pitch_time/app.py",
        "replaygain_analyzer/app.py",
        "restoration/ui/app.py",
        "stem_separator/app.py",
        "tag_editor/ui/app.py",
        "tag_field_updater/ui/app.py",
        "tempo_analyzer/app.py",
        "track_splitter/app.py",
    )
    missing = [
        rel
        for rel in writers
        if not _calls_method(
            ast.parse((root / rel).read_text(encoding="utf-8")),
            "_live_write_confirmed",
        )
    ]
    assert missing == []
    for rel in ("key_detector/app.py", "mood_analyzer/app.py"):
        source = (root / rel).read_text(encoding="utf-8")
        assert not _defines_function(source, "start_processing")
    shell = _function_node(
        (root / "audio_suite_shared/suite_app.py").read_text(encoding="utf-8"),
        "start_processing",
    )
    assert shell is not None
    assert _calls_method(shell, "_live_write_confirmed"), (
        "SuiteApp.start_processing no longer asks before a live run"
    )
