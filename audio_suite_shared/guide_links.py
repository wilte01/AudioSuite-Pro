# Changed in 4.1.0: the duration Guide targets serve the per-tool duration
# sliders now that AnalysisSetupFrame is gone (W3-7).
# Changed in 4.1.0: the Music Format Converter encoding, MP3 loudness and dither
# targets point at the shared window/card labels (W2-5).
# Changed in 3.5.1: adds the master_driver.undo guide target.
# Changed in 3.6.0: adds the Music Format Converter encoding and overwrite
# targets (WP-4).
# Changed in 3.7.0: the stem_separator.setup.mix anchor follows the renamed
# "Also write the mix:" guide bullet (WP-6).
# Changed in 3.8.0: adds the cd_ripper.setup.read_mode guide target.
"""Stable links from a window control to one section of a user guide.

Every guide link in the suite names a key in :data:`GUIDE_TARGETS`; no window
builds a guide path or a heading itself.  The target stores the guide filename,
the exact Markdown heading and an optional visible leading phrase (the anchor)
used by the in-app section reader to select the right line.

The guide filename map lives once in
:mod:`audio_suite_shared.platform_utils` (``guide_to_program``), so this module
does not keep a second copy of the folder layout.

Changed in 3.5.1: new module - stable guide section targets for the shared
Guide link, Quick Help section index, shared Setup captions and Undo window
(PLAN_2026-12-16_ui_explanations_to_guides.md, Phase 1). Phase 2 adds the
enrich and tagging tool targets; Phase 3 adds the Audio Refinery and embedded
DSP stage targets; Phase 4 adds analysis and inspection targets; Phase 5
adds repair, conversion, channel and file-handling targets. Follow-up
fixes add Audio Refinery Quick Help rows, the Master Driver ENRICH target,
a shared *Include subfolders* target for every tool that offers it, and
Quick Help sections for CD Ripper and the remaining standalone windows.
Phase 6 adds the Master Driver settings target and the Run Order Notes target.
"""

from __future__ import annotations

from dataclasses import dataclass

from .platform_utils import guide_to_program


@dataclass(frozen=True)
class GuideTarget:
    """One section of one shipped user guide.

    Attributes:
        guide: Tool folder id under ``documentation/user_guides/individual_programs``.
        guide_file: Shipped ``.docx`` filename the reader and Help button use.
        heading: Exact heading text in the Markdown guide.
        anchor: Optional visible leading text of the target paragraph or bullet.
        label: Optional short section label for the link button.
    """

    guide: str
    guide_file: str
    heading: str
    anchor: str = ""
    label: str = ""


#: Reverse of the single filename-to-folder map in ``platform_utils``.
_PROGRAM_GUIDE_FILES: dict[str, str] = {
    program: filename for filename, program in guide_to_program.items()
}

#: Guide folder ids that have no ``Overview`` heading.  The Master Driver guide
#: opens with "What the Master Driver Does" instead.
_NO_OVERVIEW: frozenset[str] = frozenset({"master_driver"})

#: One heading for each Quick Help concept, for each tool with Quick Help.
#: Only headings that exist in the guide are listed; the section index uses
#: them directly.
_QUICK_HELP_HEADINGS: dict[str, dict[str, str]] = {
    "album_art_normalizer": {
        "setup": "Setup",
        "results": "Results",
        "troubleshooting": "Troubleshooting",
    },
    "album_art_sync": {
        "setup": "Setup",
        "dry_run": "Dry Run and Live Update",
        "results": "Results",
        "troubleshooting": "Troubleshooting",
    },
    "album_genre_tagger": {
        "setup": "Setup",
        "dry_run": "Dry Run and Live Update",
        "results": "Results",
        "troubleshooting": "Troubleshooting",
    },
    "artwork_extractor": {
        "setup": "Setup Tab",
        "results": "Results Tab",
        "troubleshooting": "Troubleshooting",
    },
    "asx_extractor": {
        "setup": "Setup",
        "dry_run": "Dry Run and Permanent Extraction",
        "results": "Results",
        "troubleshooting": "Troubleshooting",
    },
    "audio_fingerprinter": {
        "setup": "GUI Setup",
        "results": "Processing and Results",
        "troubleshooting": "Troubleshooting",
    },
    "audio_joiner": {
        "setup": "Setup Tab",
        "results": "Results Tab",
        "troubleshooting": "Troubleshooting",
    },
    "audio_refinery": {
        "setup": "The Setup Tab",
        "dry_run": "Dry Run and Output Safety",
        "results": "The Results Tab",
        "troubleshooting": "Troubleshooting",
    },
    "bpm_analyzer": {
        "setup": "Setup",
        "dry_run": "Dry Run and Live Update",
        "results": "Processing and Results",
        "troubleshooting": "Troubleshooting",
    },
    # CD Ripper has a Rip tab instead of a dry-run section.
    "cd_ripper": {
        "setup": "Setup & Lookup",
        "rip": "Rip Tab",
        "results": "Results",
        "troubleshooting": "Troubleshooting",
    },
    "channel_tools": {
        "setup": "Setup Tab",
        "dry_run": "Dry Run and Live Update",
        "results": "Results Tab",
        "troubleshooting": "Troubleshooting",
    },
    "cue_sheet": {
        "setup": "Setup Tab",
        "results": "Results Tab",
        "troubleshooting": "Troubleshooting",
    },
    "duplicate_finder": {
        "setup": "Setup",
        "dry_run": "Dry Run and Live Update",
        "results": "Processing and Results",
        "troubleshooting": "Troubleshooting",
    },
    "file_reorganizer": {
        "setup": "Setup and Actions",
        "dry_run": "Dry Run, Copy, and Move",
        "results": "Results",
        "troubleshooting": "Troubleshooting",
    },
    "genre_sync": {
        "setup": "Setup",
        "results": "Processing and Results",
        "troubleshooting": "Troubleshooting",
    },
    "key_detector": {
        "setup": "Setup",
        "dry_run": "Dry Run and Live Update",
        "results": "Processing and Results",
        "troubleshooting": "Troubleshooting",
    },
    "library_stats": {
        "setup": "Scanning",
        "results": "Results Tab",
        "troubleshooting": "Troubleshooting",
    },
    "lyrics_manager": {
        "setup": "Setup",
        "dry_run": "Dry Run and Live Update",
        "results": "Results",
        "troubleshooting": "Troubleshooting",
    },
    "master_driver": {
        "setup": "The Main Window",
        "dry_run": "Shared Run Controls",
        "results": "Batch Execution",
        "troubleshooting": "Troubleshooting",
    },
    "metadata_scrubber": {
        "setup": "Setup",
        "dry_run": "Dry Run and Live Update",
        "results": "Processing and Results",
        "troubleshooting": "Troubleshooting",
    },
    "mood_analyzer": {
        "setup": "Setup",
        "dry_run": "Dry Run and Live Update",
        "results": "Processing and Results",
        "troubleshooting": "Troubleshooting",
    },
    "music_format_converter": {
        "setup": "Setup",
        "dry_run": "Dry Run and Live Update",
        "results": "Processing and Results",
        "troubleshooting": "Troubleshooting",
    },
    "pitch_time": {
        "setup": "Setup Tab",
        "results": "Results Tab",
        "troubleshooting": "Troubleshooting",
    },
    "replaygain_analyzer": {
        "setup": "Setup",
        "dry_run": "Dry Run and Live Update",
        "results": "Processing and Results",
        "troubleshooting": "Troubleshooting",
    },
    "restoration": {
        "setup": "Setup",
        "dry_run": "Dry Run and Live Update",
        "results": "Processing and Results",
        "troubleshooting": "Troubleshooting",
    },
    "spectral_repair": {
        "setup": "Making a Selection",
        "results": "The Repair Report",
        "troubleshooting": "Troubleshooting",
    },
    "spectral_viewer": {
        "setup": "Settings",
        "results": "Exporting a PNG",
        "troubleshooting": "Troubleshooting",
    },
    "stem_separator": {
        "setup": "Setup",
        "dry_run": "Dry Run and Live Update",
        "results": "Processing and Results",
        "troubleshooting": "Troubleshooting",
    },
    "tag_editor": {
        "setup": "The Window",
        "results": "Run Reports",
    },
    "tag_field_updater": {
        "setup": "Using the GUI",
        "dry_run": "Dry Run Is the Default",
        "results": "3. Results tab",
        "troubleshooting": "Troubleshooting",
    },
    "tempo_analyzer": {
        "setup": "Interface Overview",
        "results": "3. Results",
        "troubleshooting": "Troubleshooting",
    },
    "track_splitter": {
        "setup": "Setup Tab",
        "results": "Results and the Run Report",
        "troubleshooting": "Troubleshooting",
    },
    "undo_tag_edits": {
        "setup": "The Undo Tag Edits Window",
        "results": "What You See After Undoing",
        "troubleshooting": "Troubleshooting",
    },
    # Changed in 3.6.0: Waveform Editor Quick Help target headings (WP-1).
    "waveform_editor": {
        "setup": "The Window",
        "results": "Saving and Undo Save",
        "troubleshooting": "Troubleshooting",
    },
}

#: Tools that show the shared recursive caption in ``BaseSetupFrame`` and the
#: Setup heading that holds its explanation.
_RECURSIVE_HEADINGS: dict[str, str] = {
    "album_art_normalizer": "Setup",
    "album_art_sync": "Setup",
    "album_genre_tagger": "Setup",
    "asx_extractor": "Setup",
    "audio_fingerprinter": "GUI Setup",
    "bpm_analyzer": "Setup",
    "channel_tools": "Setup Tab",
    "genre_sync": "Setup",
    "key_detector": "Setup",
    "lyrics_manager": "Setup",
    "metadata_scrubber": "Setup",
    "mood_analyzer": "Setup",
    "replaygain_analyzer": "Setup",
    "restoration": "Setup",
    "stem_separator": "Setup",
    "tempo_analyzer": "1. Setup",
}

#: Tools that show the shared analysis-duration Guide target.
_DURATION_HEADINGS: dict[str, str] = {
    "key_detector": "Setup",
    "mood_analyzer": "Setup",
}

_QUICK_LABELS: dict[str, str] = {
    "overview": "Overview",
    "setup": "Setup",
    "rip": "Rip Tab",
    "dry_run": "Dry Run and Live Update",
    "results": "Results",
    "troubleshooting": "Troubleshooting",
}

#: Stable key -> target.  New links add an entry here; UI code only names a key.
GUIDE_TARGETS: dict[str, GuideTarget] = {}

#: Guide filename -> ordered ``(button label, target key)`` pairs for Quick Help.
_QUICK_HELP_TARGETS: dict[str, tuple[tuple[str, str], ...]] = {}


def _add_target(
    key: str,
    program: str,
    heading: str,
    anchor: str = "",
    label: str = "",
) -> None:
    """Register one target under *key* using the one filename map.

    Args:
        key: Stable dictionary key named by UI code.
        program: Tool folder id in ``guide_to_program``.
        heading: Exact guide heading text.
        anchor: Optional visible leading text inside that section.
        label: Optional short section label.

    Raises:
        KeyError: If *program* has no registered guide filename.
    """
    guide_file = _PROGRAM_GUIDE_FILES.get(program)
    if guide_file is None:
        raise KeyError(f"No guide file is registered for {program!r}")
    GUIDE_TARGETS[key] = GuideTarget(
        guide=program,
        guide_file=guide_file,
        heading=heading,
        anchor=anchor,
        label=label,
    )


def _build_registry() -> None:
    """Populate the overview, Quick Help, setup-caption and Undo targets."""
    for program in sorted(_PROGRAM_GUIDE_FILES):
        if program not in _NO_OVERVIEW:
            _add_target(f"{program}.overview", program, "Overview")

    for program, sections in _QUICK_HELP_HEADINGS.items():
        rows: list[tuple[str, str]] = []
        overview_key = f"{program}.overview"
        if overview_key in GUIDE_TARGETS:
            rows.append((_QUICK_LABELS["overview"], overview_key))
        for kind in ("setup", "rip", "dry_run", "results", "troubleshooting"):
            heading = sections.get(kind)
            if heading is None:
                continue
            key = f"{program}.quick.{kind}"
            _add_target(key, program, heading)
            rows.append((_QUICK_LABELS[kind], key))
        guide_file = _PROGRAM_GUIDE_FILES[program]
        _QUICK_HELP_TARGETS[guide_file] = tuple(rows)

    for program, heading in _RECURSIVE_HEADINGS.items():
        _add_target(
            f"{program}.setup.recursive",
            program,
            heading,
            anchor="Include subfolders",
        )

    for program, heading in _DURATION_HEADINGS.items():
        _add_target(
            f"{program}.setup.duration",
            program,
            heading,
            anchor="Analysis Duration",
        )

    _add_target(
        "undo_tag_edits.what_can_be_undone",
        "undo_tag_edits",
        "What Can Be Undone",
        anchor="Every time you run a tag-editing tool",
        label="What can be undone",
    )
    _add_target(
        "master_driver.enrich.include_subfolders",
        "master_driver",
        "ENRICH",
        anchor="Above the cards,",
        label="Include subfolders",
    )
    _add_target(
        "master_driver.settings",
        "master_driver",
        "SETTINGS",
        anchor="SETTINGS contains the Colour Palette",
        label="Settings",
    )
    _add_target(
        "master_driver.run_order",
        "master_driver",
        "Run Order Notes",
        label="Run order",
    )
    _add_target(
        "master_driver.undo",
        "master_driver",
        "UNDO",
        anchor="UNDO holds the Undo Tag Edits card",
        label="Undo Tag Edits",
    )

    # Phase 2: enrich and tagging tools.
    _add_target(
        "album_art_normalizer.setup.intro",
        "album_art_normalizer",
        "Setup",
        anchor="Setup contains the folder picker",
        label="Setup",
    )
    _add_target(
        "album_art_normalizer.setup.rules",
        "album_art_normalizer",
        "Image Processing Rules",
        anchor="Artwork is converted to RGB",
        label="Image rules",
    )
    _add_target(
        "album_genre_tagger.setup.min_coverage",
        "album_genre_tagger",
        "Setup",
        anchor="Minimum Coverage",
        label="Coverage",
    )
    _add_target(
        "album_genre_tagger.supported",
        "album_genre_tagger",
        "Supported Input and Output",
        anchor="Input tag: TITLEGENRE",
        label="Supported formats",
    )
    _add_target(
        "artwork_extractor.setup.sidecar",
        "artwork_extractor",
        "Setup Tab",
        anchor="Sidecar name",
        label="Sidecar name",
    )
    _add_target(
        "artwork_extractor.what_gets_written",
        "artwork_extractor",
        "What Gets Written",
        anchor="A picture the suite can name",
        label="What gets written",
    )
    _add_target(
        "audio_fingerprinter.setup.api_key",
        "audio_fingerprinter",
        "GUI Setup",
        anchor="AcoustID API Key",
        label="API key",
    )
    _add_target(
        "audio_fingerprinter.setup.write_tags",
        "audio_fingerprinter",
        "GUI Setup",
        anchor="Write AcoustID tags to matched files",
        label="Tag writing",
    )
    _add_target(
        "audio_fingerprinter.setup.mbids",
        "audio_fingerprinter",
        "GUI Setup",
        anchor="Also write MusicBrainz identifiers",
        label="MusicBrainz tags",
    )
    _add_target(
        "audio_fingerprinter.setup.musicbrainz",
        "audio_fingerprinter",
        "MusicBrainz Enrichment and ISRCs",
        anchor="Enrichment is an addition to the AcoustID result",
        label="MusicBrainz lookup",
    )
    _add_target(
        "audio_fingerprinter.setup.write_isrc",
        "audio_fingerprinter",
        "GUI Setup",
        anchor="Also write the retrieved ISRCs",
        label="ISRC write",
    )
    _add_target(
        "audio_fingerprinter.setup.submit_isrc",
        "audio_fingerprinter",
        "Submitting ISRCs to MusicBrainz",
        anchor="Submission is the reverse direction of enrichment",
        label="ISRC submission",
    )
    _add_target(
        "audio_fingerprinter.setup.isrc_rules",
        "audio_fingerprinter",
        "Submitting ISRCs to MusicBrainz",
        anchor="A submission is an edit in your account",
        label="Submission rules",
    )
    _add_target(
        "audio_fingerprinter.setup.album_match",
        "audio_fingerprinter",
        "GUI Setup",
        anchor="Album Match",
        label="Album Match",
    )
    _add_target(
        "genre_sync.setup.rules",
        "genre_sync",
        "Genre Resolution Rules",
        anchor="For each file, the resolver applies these rules in order",
        label="Resolution rules",
    )
    _add_target(
        "lyrics_manager.setup.lyric_source",
        "lyrics_manager",
        "Setup",
        anchor="Lyric Source",
        label="Lyric matching",
    )
    _add_target(
        "lyrics_manager.setup.skip_existing",
        "lyrics_manager",
        "Setup",
        anchor="Skip files that already have lyrics",
        label="Skip existing",
    )
    _add_target(
        "lyrics_manager.setup.plain_fallback",
        "lyrics_manager",
        "Setup",
        anchor="Store unsynced lyrics when no synced lyrics are available",
        label="Plain-text storage",
    )
    _add_target(
        "replaygain_analyzer.setup.target",
        "replaygain_analyzer",
        "Setup",
        anchor="Target LUFS Level",
        label="Target levels",
    )
    _add_target(
        "replaygain_analyzer.setup.mp3_gain",
        "replaygain_analyzer",
        "Setup",
        anchor="Apply track gain losslessly to MP3 files",
        label="MP3 track gain",
    )
    _add_target(
        "tag_field_updater.setup.fields",
        "tag_field_updater",
        "1. Setup tab",
        anchor="The tool targets",
        label="Tag fields",
    )
    _add_target(
        "tag_field_updater.setup.filename",
        "tag_field_updater",
        "1. Setup tab",
        anchor="Pattern box",
        label="Filename patterns",
    )
    _add_target(
        "tag_field_updater.setup.only_fill_blanks",
        "tag_field_updater",
        "1. Setup tab",
        anchor="Only fill blank tags",
        label="Only fill blanks",
    )

    # Phase 3: Audio Refinery and embedded DSP stages.
    _add_target(
        "audio_refinery.plugins.worker",
        "audio_refinery",
        "Plugins",
        anchor="The chain renders in a separate worker process",
        label="Plugins",
    )
    _add_target(
        "audio_refinery.plugins.parameters",
        "audio_refinery",
        "Plugins",
        anchor="Parameters…",
        label="Plugin parameters",
    )
    _add_target(
        "audio_refinery.results.album",
        "audio_refinery",
        "The Results Tab",
        anchor="An album run adds the album report table",
        label="Album report",
    )
    _add_target(
        "audio_refinery.setup.subfolders",
        "audio_refinery",
        "Include Subfolders",
        anchor="Off by default.",
        label="Subfolders",
    )
    _add_target(
        "audio_refinery.best_audio",
        "audio_refinery",
        "Best Audio",
        anchor="Neither Best Audio nor Preview decisions ever changes",
        label="Best Audio",
    )
    _add_target(
        "audio_refinery.overview.stage_order",
        "audio_refinery",
        "Overview",
        anchor="Audio Refinery is a single-pass audio processing pipeline",
        label="Stage order",
    )
    _add_target(
        "audio_refinery.trim.stream_copy",
        "audio_refinery",
        "Silence Trimmer / Fader",
        anchor="Exact trim accuracy",
        label="Stream copy",
    )
    _add_target(
        "audio_refinery.noise.profile",
        "audio_refinery",
        "Noise Reduction",
        anchor="Engine - Spectral gate (profile)",
        label="Auto profile",
    )
    _add_target(
        "audio_refinery.noise.neural",
        "audio_refinery",
        "Noise Reduction",
        anchor="Engine - RNNoise",
        label="RNNoise engine",
    )
    _add_target(
        "audio_refinery.noise.dpdfnet",
        "audio_refinery",
        "Noise Reduction",
        anchor="Engine - DPDFNet",
        label="DPDFNet engine",
    )
    _add_target(
        "audio_refinery.eq.bypass",
        "audio_refinery",
        "Parametric EQ",
        anchor="Bypass:",
        label="Bypass",
    )
    _add_target(
        "audio_refinery.dynamics",
        "audio_refinery",
        "Dynamics",
        label="Dynamics",
    )
    _add_target(
        "audio_refinery.normalise.target_mode",
        "audio_refinery",
        "Audio Normaliser",
        anchor="Target:",
        label="Target mode",
    )
    _add_target(
        "audio_refinery.normalise.strategy",
        "audio_refinery",
        "Audio Normaliser",
        anchor="Strategy:",
        label="Strategy",
    )
    _add_target(
        "audio_refinery.normalise.album",
        "audio_refinery",
        "Audio Normaliser",
        anchor="Album loudness:",
        label="Album loudness",
    )
    _add_target(
        "audio_refinery.normalise.tolerance",
        "audio_refinery",
        "Audio Normaliser",
        anchor="Tolerance:",
        label="Tolerance",
    )
    _add_target(
        "audio_refinery.dry_run.clicks",
        "audio_refinery",
        "Dry Run and Output Safety",
        anchor="In Dry Run, each valid file is loaded",
        label="Dry run",
    )
    _add_target(
        "audio_refinery.enhance.editor",
        "audio_refinery",
        "Audio Enhancer",
        anchor="Changes in the Custom DSP editor apply immediately",
        label="Custom DSP editor",
    )

    # Phase 4: analysis and inspection.
    _add_target(
        "bpm_analyzer.setup.bpm_range",
        "bpm_analyzer",
        "Detection Behaviour",
        anchor="Outside-range tempo",
        label="BPM range",
    )
    _add_target(
        "bpm_analyzer.setup.analysis_duration",
        "bpm_analyzer",
        "Setup",
        anchor="Analysis Duration",
        label="Analysis Duration",
    )
    _add_target(
        "key_detector.setup.parallel",
        "key_detector",
        "Setup",
        anchor="Parallel Processing",
        label="Parallel Processing",
    )
    _add_target(
        "mood_analyzer.model",
        "mood_analyzer",
        "Mood Model",
        anchor="The signal mood engine scores two axes.",
        label="Mood Model",
    )
    _add_target(
        "mood_analyzer.setup.parallel",
        "mood_analyzer",
        "Setup",
        anchor="Parallel Processing",
        label="Parallel Processing",
    )
    _add_target(
        "tempo_analyzer.prerequisite",
        "tempo_analyzer",
        "Prerequisite - BPM tags required",
        label="BPM tags required",
    )
    _add_target(
        "cd_ripper.setup.verification",
        "cd_ripper",
        "Rip Verification",
        anchor="When verification is enabled",
        label="Rip Verification",
    )
    _add_target(
        "cd_ripper.setup.read_mode",
        "cd_ripper",
        "Setup & Lookup",
        anchor="Read Mode: Burst reads each chunk once",
        label="Read Mode",
    )
    _add_target(
        "cd_ripper.setup.tracks",
        "cd_ripper",
        "Setup & Lookup",
        anchor="Track metadata",
        label="Track metadata",
    )
    _add_target(
        "cd_ripper.setup.lookup",
        "cd_ripper",
        "Setup & Lookup",
        anchor="The Rip and Results tabs",
        label="Setup & Lookup",
    )
    _add_target(
        "cd_ripper.results",
        "cd_ripper",
        "Results",
        anchor="Results shows succeeded and failed counts",
        label="Results",
    )
    _add_target(
        "cd_ripper.c2.diagnostic",
        "cd_ripper",
        "C2 Reliability Diagnostic",
        anchor="Test C2 Reliability reads a small region twice",
        label="C2 Reliability Diagnostic",
    )
    _add_target(
        "library_stats.setup.read_only",
        "library_stats",
        "Overview",
        anchor="Library Statistics Dashboard scans a music library",
        label="Read-only scan and report",
    )
    _add_target(
        "spectral_repair.making_a_selection",
        "spectral_repair",
        "Making a Selection",
        anchor="You can select a region in either of two ways",
        label="Making a Selection",
    )

    # Phase 5: repair, conversion, channel and file-handling utilities.
    _add_target(
        "restoration.overview.modes",
        "restoration",
        "Overview",
        anchor="One run applies one mode",
        label="Repair modes",
    )
    _add_target(
        "restoration.declip.plateau",
        "restoration",
        "How Detection Works",
        anchor="Clean context must exist on both sides",
        label="Plateau rules",
    )
    _add_target(
        "restoration.decrackle",
        "restoration",
        "De-crackle",
        anchor=(
            "A click is a sample (or a very short run) that stands far above "
            "its own neighbourhood."
        ),
        label="De-crackle",
    )
    _add_target(
        "restoration.wow_flutter",
        "restoration",
        "Wow and flutter",
        anchor="At each frame the ratio",
        label="Wow and flutter",
    )
    _add_target(
        "restoration.dereverb",
        "restoration",
        "De-reverb",
        anchor="A room is not a filter you can undo with its inverse",
        label="De-reverb",
    )
    _add_target(
        "restoration.setup.defaults",
        "restoration",
        "Setup",
        anchor="Clipping threshold:",
        label="Defaults",
    )
    _add_target(
        "track_splitter.boundary",
        "track_splitter",
        "Boundary Rules",
        anchor="Each track is cut sample-accurately by re-encoding",
        label="Boundary Rules",
    )
    _add_target(
        "channel_tools.setup.intro",
        "channel_tools",
        "Overview",
        anchor="The rule is applied to each file's samples",
        label="In-place rules",
    )
    _add_target(
        "duplicate_finder.setup.exact",
        "duplicate_finder",
        "Setup",
        anchor="Exact matching:",
        label="Exact matching",
    )
    _add_target(
        "duplicate_finder.setup.threshold",
        "duplicate_finder",
        "Setup",
        anchor="Similarity threshold:",
        label="Similarity threshold",
    )
    _add_target(
        "duplicate_finder.setup.quarantine",
        "duplicate_finder",
        "Setup",
        anchor="Quarantine folder:",
        label="Quarantine folder",
    )
    _add_target(
        "duplicate_finder.safety",
        "duplicate_finder",
        "Safety and Recovery",
        anchor="A dry run changes nothing at all.",
        label="Safety and Recovery",
    )
    _add_target(
        "music_format_converter.setup.output",
        "music_format_converter",
        "Setup",
        anchor="Output Directory:",
        label="Output Directory",
    )
    _add_target(
        "music_format_converter.quality",
        "music_format_converter",
        "Quality Options",
        anchor="Higher quality presets give better quality and larger files.",
        label="Quality Options",
    )
    _add_target(
        "music_format_converter.setup.sample_rate",
        "music_format_converter",
        "Setup",
        anchor="Sample Rate:",
        label="Sample Rate",
    )
    _add_target(
        "music_format_converter.setup.bit_depth",
        "music_format_converter",
        "Setup",
        anchor="Bit Depth:",
        label="Bit Depth",
    )
    _add_target(
        "music_format_converter.setup.mp3_loudness",
        "music_format_converter",
        "Setup",
        anchor="Normalize MP3 output to target loudness:",
        label="MP3 loudness",
    )
    _add_target(
        "music_format_converter.setup.dither",
        "music_format_converter",
        "Setup",
        anchor="Apply TPDF dither when reducing bit depth:",
        label="Dither",
    )
    _add_target(
        "music_format_converter.setup.encoding",
        "music_format_converter",
        "Setup",
        anchor="Rate Mode and Bitrate (kbps):",
        label="Encoding Options",
    )
    _add_target(
        "music_format_converter.setup.overwrite",
        "music_format_converter",
        "Setup",
        anchor="If Output Exists:",
        label="Overwrite Rule",
    )
    _add_target(
        "cue_sheet.overview_content",
        "cue_sheet",
        "Overview",
        anchor="The sheet is the same text",
        label="CUE sheet",
    )
    _add_target(
        "audio_joiner.join_behaviour",
        "audio_joiner",
        "Overview",
        anchor="A straight join is a stream copy",
        label="Join behaviour",
    )
    _add_target(
        "pitch_time.overview_behaviour",
        "pitch_time",
        "Overview",
        anchor="Pitch / Time changes one thing about every file in a folder",
        label="How it works",
    )
    _add_target(
        "stem_separator.output_layout",
        "stem_separator",
        "Output Layout",
        anchor="Each source file writes into its own folder",
        label="Output layout",
    )
    _add_target(
        "stem_separator.setup.mix",
        "stem_separator",
        "Setup",
        anchor="Also write the mix:",
        label="Mix file",
    )

    # Phase 7: the File Reorganizer action caption.
    _add_target(
        "file_reorganizer.setup.dry_run",
        "file_reorganizer",
        "Setup and Actions",
        anchor="Mode:",
        label="Mode",
    )


_build_registry()


def get_target(key: str) -> GuideTarget:
    """Return the target registered under *key*.

    Args:
        key: Stable target key named by UI code.

    Returns:
        The matching :class:`GuideTarget`.

    Raises:
        KeyError: If the key is not in :data:`GUIDE_TARGETS`.
    """
    try:
        return GUIDE_TARGETS[key]
    except KeyError as exc:
        raise KeyError(f"Unknown guide target: {key!r}") from exc


def overview_target_key(guide_file: str) -> str | None:
    """Return the target key for *guide_file*'s Overview, if it has one.

    Args:
        guide_file: Shipped guide filename, such as ``BPM_Analyzer_User_Guide.docx``.

    Returns:
        The stable overview target key, or ``None`` for a guide with no Overview.
    """
    for key, target in GUIDE_TARGETS.items():
        if target.guide_file == guide_file and key.endswith(".overview"):
            return key
    return None


def quick_help_targets(guide_file: str) -> tuple[tuple[str, str], ...]:
    """Return the ordered Quick Help links for *guide_file*.

    Args:
        guide_file: Shipped guide filename.

    Returns:
        ``(button label, target key)`` pairs for sections that exist in the
        guide.  An unknown guide yields an empty tuple.
    """
    return _QUICK_HELP_TARGETS.get(guide_file, ())
