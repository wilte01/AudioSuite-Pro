"""Parity lock: each tool's window and Master Driver card show the same parameters.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md P0-4,
CT-1).  The registry covers all 33 surfaces of AUDIT_2026-12-26.  Channel Tools,
Track Splitter, Tag-Based File Reorganizer, CD Ripper, Album Art Normalizer and
Music Format Converter are compared live; every later wave names its audit
section and the reason the entry is still deferred, so the set cannot silently
shrink.  A slider's displayed value label is compared too, so a choice slider
that shows raw ids instead of its choice labels fails (W2-4).  W2-5 adds the
first named parity exception: the window's interactive `Ask` overwrite rule
stays window-only because a batch cannot prompt, and the card offers
`Replace`, `Skip` and `Rename` with `Replace` as its default.
Changed in 4.1.0: W3-1 makes Metadata Scrubber live and adds its four-switch
contract, the custom-tag card note and its external card-setting entry.
Changed in 4.1.0: W3-2 makes ReplayGain Analyzer live and adds the canonical
Target LUFS Level, Tag format and lossless MP3 gain controls shared by both
surfaces.
Changed in 4.1.0: W3-3 makes Album Genre Tagger live and adds the canonical
Minimum Coverage (%): label shared by both surfaces.
Changed in 4.1.0: W3-4 makes Album Art Sync live and adds the canonical
Embedded Res: and Purge Hidden System Art controls shared by both surfaces.
Changed in 4.1.0: W3-5 makes BPM Analyzer live and adds the canonical BPM
Range (Min - Max):, Analysis Duration (s):, Parallel Processing and Workers:
controls shared by both surfaces.
Changed in 4.1.0: W3-6 makes Key Detector live and adds the canonical Include
subfolders, Analysis Duration (s):, Parallel Processing and Workers: controls
shared by both surfaces, with its own duration and worker bounds.
Changed in 4.1.0: W3-7 makes Mood Analyzer live and adds the canonical Include
subfolders, Analysis Duration (s):, Parallel Processing and Workers: controls
shared by both surfaces, with the same duration and worker bounds.
Changed in 4.1.0: W3-8 makes Lyrics Manager live and adds the canonical
Include subfolders, Lyric Source:, Request Timeout (s):, both write switches,
Parallel Processing and Workers: controls shared by both surfaces.
Changed in 4.1.0: W3-9 makes Tempo Analyzer live and adds the canonical
Include subfolders and Tempo Naming Scheme: controls shared by both surfaces.
Changed in 4.1.0: W3-10 makes Genre Sync live and adds its Include subfolders
control shared by both surfaces.
Changed in 4.1.0: W4-1 makes Restoration (Declip) live and compares its ordered
stage-list editor, mode choice and six sliders across both surfaces; the floor
lock quotes the Restoration and Audio Joiner Destroy handlers' tk.Event
annotations for Python 3.11.
Changed in 4.1.0: W4-2 makes Spectral Repair live and compares its single
Time (s): row with the 0 = to end rule, its operation and heal choices and its
attenuation and FFT sliders across both surfaces; the Regions editor stays
window-only with a card note.
Changed in 4.1.0: W4-3 makes Tag Field Updater live and compares its rule
template and saved group rows, filename switch, required hint, multi-line
pattern box, blank-fill switch and dry-run note across both surfaces.
Changed in 4.1.0: W4-4 makes Audio Joiner live and compares its ordered
segment-list editor, output row, gap and crossfade sliders and stream-copy
switch across both surfaces, and locks the shared output Browse dialog.
Changed in 4.1.0: W4-5 makes Stem Separator live and compares its fifteen
shared controls, group headings, three-column stem grid, required hint and
output Browse dialog across both surfaces.
Changed in 4.1.0: W4-6 makes Waveform Editor live and compares its edit-script
row, in-place switch, output folder, output format, validation caption and
interactive-only card note across both surfaces.
Changed in 4.1.0: W4-7 makes Spectral Viewer live and compares its export
folder, one-row Time (s): window, Max frequency (Hz): label, colour-range and
FFT-size sliders, Colour map: choice and validation caption across both
surfaces.
Changed in 4.1.0: W4-8 makes Duplicate Finder live and compares its Exact
matching, Similarity threshold, On duplicate and Quarantine folder controls,
shared hint captions, Browse dialog and saved-store lifecycle across both
surfaces.
Changed in 4.1.0: W4-9 makes Library Statistics Dashboard live and compares
its Scan Mode choice, five optional export rows, Camelot switch, shared
export dialogs and saved-store lifecycle across both surfaces.
Changed in 4.1.0: W4-10 makes Artwork Extractor live and compares its Include
subfolders, Sidecar name and Replace an existing sidecar controls, shared
caption column and saved-store lifecycle across both surfaces.
Changed in 4.1.0: W4-11 makes CUE Sheet Generator live and compares its Sheet
file (optional), Album title and Album artist controls, shared Browse dialog and
saved-store lifecycle across both surfaces.
Changed in 4.1.0: W4-12 makes Pitch / Time live and compares its Tempo/Pitch
radio choice, rate and semitone sliders, shared saved-store lifecycle and radio
choice reader across both surfaces; the live Setting caption stays window-only
feedback.
Changed in 4.1.0: W4-13 makes Tag Editor live and asserts its card has no
parameter rows and shows the shared no-batch-settings note, with both guides
repeating it.
Changed in 4.1.0: W4-14 makes ASX Playlist Extractor live and compares its
Include subfolders control and canonical Guide link across both surfaces.
Changed in 4.1.0: W5-1 makes Audio Refinery live and compares the embedded
REFINE tab's controls with the standalone Setup tab, including the three
stage-mode selectors.
Changed in 4.1.0: Audio Refinery parity also locks SELECT ALL at the front of
the Run Controls strip and a live Clear Logs option on both surfaces.
"""

from __future__ import annotations

import ast
import os
import sys
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import ttk
from types import SimpleNamespace
from typing import Any

import pytest

import audio_suite_shared.suite_config as suite_config
from audio_suite_shared import channel_ops
from audio_suite_shared.constants import default_max_workers
from audio_suite_shared.ui_driver_controls import DriverControlsPanel
from channel_tools.app import ChannelToolsApp
from channel_tools.core import parameters
from duplicate_finder.core import parameters as duplicate_parameters
from duplicate_finder.core.disposition import LABELS as DUPLICATE_LABELS
from file_reorganizer.core.defaults import DEFAULT_SPECIFIC, DEFAULT_VARIOUS
from library_stats.core import parameters as library_stats_parameters
from master_driver.ui.cards import channel_tools_card
from music_format_converter.core.formats import ALL_OUTPUT_FORMATS
from stem_separator.core.models import (
    BIT_DEPTH_CHOICES,
    MODEL_CHOICES,
    OUTPUT_FORMATS,
    SAMPLE_RATE_CHOICES,
    SIX_STEM_NAMES,
)
from tag_field_updater.core.filename_patterns import DEFAULT_PATTERNS
from tests.tk_cleanup import destroy_tk_tree


@dataclass(frozen=True)
class Control:
    """One parameter control read from a built surface."""

    kind: str
    label: str
    choices: tuple[str, ...] = ()
    bounds: tuple[float, float] | None = None
    step: float | None = None
    default: Any = None
    #: Text printed above a slider track (the chosen choice label).
    value_text: str = ""


@dataclass(frozen=True)
class Surface:
    """One comparable surface in the parity registry."""

    name: str
    audit: str
    status: str
    reason: str = ""


#: Every surface in audit §2: 11 ENRICH, 20 UTILITIES and 2 REFINE/UNDO tabs.
SURFACES: tuple[Surface, ...] = (
    Surface("Metadata Scrubber", "§4.1", "live"),
    Surface("Audio Fingerprinter", "§4.2", "live"),
    Surface("ReplayGain Analyzer", "§4.3", "live"),
    Surface("Album Genre Tagger", "§4.4", "live"),
    Surface("Genre Sync", "§4.5", "live"),
    Surface("Album Art Sync", "§4.6", "live"),
    Surface("BPM Analyzer", "§4.7", "live"),
    Surface("Tempo Analyzer", "§4.8", "live"),
    Surface("Key Detector", "§4.9", "live"),
    Surface("Mood Analyzer", "§4.10", "live"),
    Surface("Lyrics Manager", "§4.11", "live"),
    Surface("Album Art Normalizer", "§5.1", "live"),
    Surface("Artwork Extractor", "§5.2", "live"),
    Surface("ASX Playlist Extractor", "§5.3", "live"),
    Surface("CD Ripper", "§5.4", "live"),
    Surface("Music Format Converter", "§5.5", "live"),
    Surface("CUE Sheet Generator", "§5.6", "live"),
    Surface("Channel Tools", "§5.7", "pilot"),
    Surface("Library Statistics Dashboard", "§5.8", "live"),
    Surface("Spectral Viewer", "§5.9", "live"),
    Surface("Duplicate Finder", "§5.10", "live"),
    Surface("Restoration (Declip)", "§5.11", "live"),
    Surface("Spectral Repair", "§5.12", "live"),
    Surface("Tag-Based File Reorganizer", "§5.13", "live"),
    Surface("Tag Editor", "§5.14", "live"),
    Surface("Tag Field Updater", "§5.15", "live"),
    Surface("Track Splitter", "§5.16", "live"),
    Surface("Audio Joiner", "§5.17", "live"),
    Surface("Pitch / Time", "§5.18", "live"),
    Surface("Stem Separator", "§5.19", "live"),
    Surface("Waveform Editor", "§5.20", "live"),
    Surface("Undo Tag Edits", "§6.1", "deferred", "Phase 5 wave not started"),
    Surface("Audio Refinery", "§6.2", "live"),
)

#: The canonical Channel Tools contract from the plan's Phase 1 target table.
EXPECTED_CHANNEL_TOOLS: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(
        kind="choice",
        label="Operation:",
        choices=tuple(spec.label for spec in channel_ops.OPERATIONS.values()),
        default="Mono, arithmetic mean (0.5 x (L + R))",
    ),
    Control(
        kind="slider",
        label="Width (percent):",
        bounds=(0.0, 400.0),
        step=5.0,
        default=100.0,
    ),
    Control(
        kind="choice",
        label="Dual-mono source:",
        choices=("Left", "Right"),
        default="Left",
    ),
    Control(
        kind="choice",
        label="Invert target:",
        choices=("Both sides", "Left only", "Right only"),
        default="Both sides",
    ),
)

#: The canonical Track Splitter contract from the plan's W2-1 row.
TRACK_SPLITTER_BOUNDARY_LABELS: tuple[str, ...] = (
    "Midpoint (half either side)",
    "Cut at silence start",
    "Cut at silence end",
)

EXPECTED_TRACK_SPLITTER: tuple[Control, ...] = (
    Control(kind="folder", label="Tracks go to:", default=""),
    Control(
        kind="slider",
        label="Minimum silence (ms):",
        bounds=(50.0, 5000.0),
        step=10.0,
        default=700.0,
    ),
    Control(
        kind="slider",
        label="Silence threshold (dBFS):",
        bounds=(-120.0, -1.0),
        step=1.0,
        default=-45.0,
    ),
    Control(
        kind="slider",
        label="Minimum track (ms):",
        bounds=(500.0, 60000.0),
        step=100.0,
        default=5000.0,
    ),
    Control(
        kind="choice",
        label="Boundary:",
        choices=TRACK_SPLITTER_BOUNDARY_LABELS,
        default=TRACK_SPLITTER_BOUNDARY_LABELS[0],
    ),
    Control(kind="text", label="Naming pattern:", default="{track:02d} - {title}"),
    Control(
        kind="switch",
        label="Write a CUE sheet describing the source's track starts",
        default=True,
    ),
)


#: The canonical Tag-Based File Reorganizer contract from the plan's W2-2 row.
EXPECTED_FILE_REORGANIZER: tuple[Control, ...] = (
    Control(kind="folder", label="Destination Directory:", default=""),
    Control(
        kind="choice",
        label="Action:",
        choices=("Copy", "Move"),
        default="Copy",
    ),
    Control(
        kind="multiline",
        label="Specific Artists Pattern:",
        default=DEFAULT_SPECIFIC,
    ),
    Control(
        kind="multiline",
        label="Various Artists Pattern:",
        default=DEFAULT_VARIOUS,
    ),
)


#: The canonical CD Ripper contract from the plan's W2-3 row.
EXPECTED_CD_RIPPER: tuple[Control, ...] = (
    Control(kind="folder", label="Output Directory:", default=""),
    Control(
        kind="choice",
        label="Output Format:",
        choices=("FLAC", "MP3", "OGG", "M4A", "WAV", "Opus"),
        default="FLAC",
    ),
    Control(
        kind="slider",
        label="Quality:",
        bounds=(0.0, 2.0),
        step=1.0,
        default=0.0,
        value_text="Level 8 (max compression)",
    ),
    Control(
        kind="switch",
        label="Write CUE sheet alongside ripped tracks",
        default=False,
    ),
    Control(
        kind="choice",
        label="Verify Rips:",
        choices=("twice", "accuraterip", "off"),
        default="twice",
    ),
    Control(
        kind="switch",
        label="Test and copy (verify all tracks first)",
        default=False,
    ),
    Control(
        kind="choice",
        label="Read Mode:",
        choices=("burst", "secure", "paranoid"),
        default="secure",
    ),
    Control(kind="text", label="Read Attempts (Paranoid only):", default="4"),
)

#: The card adds only the batch track filter at the top of the same rows.
EXPECTED_CD_RIPPER_CARD: tuple[Control, ...] = (
    Control(kind="text", label="Tracks:", default=""),
) + EXPECTED_CD_RIPPER


#: The canonical Album Art Normalizer contract from the plan's W2-4 row.
EXPECTED_ALBUM_ART_NORMALIZER: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(
        kind="slider",
        label="Embedded Image Resolution:",
        bounds=(0.0, 3.0),
        step=1.0,
        default=1.0,
        value_text="800×800",
    ),
)


#: The canonical Audio Fingerprinter contract from the plan's W2-6 row.
EXPECTED_FINGERPRINTER: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(
        kind="folder",
        label="fpcalc Binary (auto-detected if empty):",
        default="",
    ),
    Control(
        kind="switch",
        label="Look up tracks in the AcoustID database",
        default=True,
    ),
    Control(kind="text", label="AcoustID API Key:", default=""),
    Control(
        kind="switch",
        label="Write AcoustID tags to matched files",
        default=False,
    ),
    Control(
        kind="switch",
        label="Also write MusicBrainz identifiers (track / artist / album) on a match",
        default=False,
    ),
    Control(kind="text", label="MBID Region:", default=""),
    Control(kind="switch", label="Query MusicBrainz directly", default=False),
    Control(kind="switch", label="Also write the retrieved ISRCs", default=False),
    Control(
        kind="switch",
        label="Submit the files' own ISRCs to MusicBrainz",
        default=False,
    ),
    Control(
        kind="text",
        label="MusicBrainz Token (OAuth, scope submit_isrc):",
        default="",
    ),
    Control(kind="switch", label="Album Match", default=False),
    Control(
        kind="slider",
        label="Min Score:",
        bounds=(0.0, 1.0),
        step=0.05,
        default=0.5,
    ),
    Control(
        kind="slider",
        label="Max Length (sec):",
        bounds=(1.0, 600.0),
        step=1.0,
        default=120.0,
    ),
)


#: The canonical Metadata Scrubber contract from the plan's W3-1 row.
EXPECTED_METADATA_SCRUBBER: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(
        kind="switch",
        label="Preserve Lyrics (USLT/SYLT)",
        default=True,
    ),
    Control(
        kind="switch",
        label="Preserve Album Artist (TPE2)",
        default=True,
    ),
    Control(
        kind="switch",
        label="Preserve Embedded Art (APIC)",
        default=True,
    ),
)


#: The canonical ReplayGain Analyzer contract from the plan's W3-2 row.
EXPECTED_REPLAYGAIN: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(
        kind="slider",
        label="Target LUFS Level:",
        bounds=(0.0, 4.0),
        step=1.0,
        default=2.0,
        value_text="-16.0",
    ),
    Control(
        kind="choice",
        label="Tag format:",
        choices=("Auto", "ReplayGain", "R128"),
        default="Auto",
    ),
    Control(
        kind="switch",
        label="Apply track gain losslessly to MP3 files",
        default=False,
    ),
)


#: The canonical Album Genre Tagger contract from the plan's W3-3 row.
EXPECTED_ALBUM_GENRE: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(
        kind="slider",
        label="Minimum Coverage (%):",
        bounds=(0.0, 100.0),
        step=1.0,
        default=50.0,
    ),
)


#: The canonical Album Art Sync contract from the plan's W3-4 row.
EXPECTED_ALBUM_ART_SYNC: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(
        kind="slider",
        label="Embedded Res:",
        bounds=(0.0, 3.0),
        step=1.0,
        default=1.0,
        value_text="800",
    ),
    Control(
        kind="slider",
        label="Min Image Dimension (px):",
        bounds=(0.0, 6.0),
        step=1.0,
        default=3.0,
        value_text="500",
    ),
    Control(
        kind="slider",
        label="Album Match Threshold:",
        bounds=(0.0, 7.0),
        step=1.0,
        default=4.0,
        value_text="0.85",
    ),
    Control(kind="switch", label="Purge Hidden System Art", default=True),
)


#: The canonical BPM Analyzer contract from the plan's W3-5 row.
EXPECTED_BPM: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(
        kind="slider",
        label="BPM Range (Min - Max):",
        bounds=(40.0, 300.0),
        step=1.0,
        default=75.0,
        value_text="",
    ),
    Control(
        kind="slider",
        label="BPM Range (Min - Max):",
        bounds=(60.0, 400.0),
        step=1.0,
        default=175.0,
        value_text="",
    ),
    Control(
        kind="slider",
        label="Analysis Duration (s):",
        bounds=(10.0, 300.0),
        step=10.0,
        default=30.0,
        value_text="",
    ),
    Control(kind="switch", label="Parallel Processing", default=False),
    Control(
        kind="slider",
        label="Workers:",
        bounds=(1.0, 8.0),
        step=1.0,
        default=float(default_max_workers()),
        value_text="",
    ),
)


#: The canonical Key Detector contract from the plan's W3-6 row.
EXPECTED_KEY: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(
        kind="slider",
        label="Analysis Duration (s):",
        bounds=(10.0, 600.0),
        step=10.0,
        default=90.0,
        value_text="",
    ),
    Control(kind="switch", label="Parallel Processing", default=False),
    Control(
        kind="slider",
        label="Workers:",
        bounds=(1.0, 8.0),
        step=1.0,
        default=float(default_max_workers()),
        value_text="",
    ),
)


#: The canonical Mood Analyzer contract from the plan's W3-7 row.
EXPECTED_MOOD: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(
        kind="slider",
        label="Analysis Duration (s):",
        bounds=(10.0, 600.0),
        step=10.0,
        default=90.0,
        value_text="",
    ),
    Control(kind="switch", label="Parallel Processing", default=False),
    Control(
        kind="slider",
        label="Workers:",
        bounds=(1.0, 8.0),
        step=1.0,
        default=float(default_max_workers()),
        value_text="",
    ),
)


#: The canonical Lyrics Manager contract from the plan's W3-8 row.
EXPECTED_LYRICS: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(
        kind="choice",
        label="Lyric Source:",
        choices=("lrclib", "sidecar"),
        default="lrclib",
    ),
    Control(
        kind="slider",
        label="Request Timeout (s):",
        bounds=(1.0, 60.0),
        step=1.0,
        default=10.0,
        value_text="",
    ),
    Control(
        kind="switch",
        label="Skip files that already have lyrics",
        default=True,
    ),
    Control(
        kind="switch",
        label="Store unsynced lyrics when no synced lyrics are available",
        default=True,
    ),
    Control(kind="switch", label="Parallel Processing", default=False),
    Control(
        kind="slider",
        label="Workers:",
        bounds=(1.0, 8.0),
        step=1.0,
        default=float(default_max_workers()),
        value_text="",
    ),
)


#: The canonical Tempo Analyzer contract from the plan's W3-9 row.
EXPECTED_TEMPO: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(
        kind="choice",
        label="Tempo Naming Scheme:",
        choices=(
            "Italian",
            "English",
            "Descriptive",
            "Numeric",
            "Simplified",
            "Dance",
            "Running",
        ),
        default="Italian",
    ),
)


#: The canonical Genre Sync contract from the plan's W3-10 row.
EXPECTED_GENRE_SYNC: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
)


#: The canonical Restoration (Declip) contract from the plan's W4-1 row.
EXPECTED_RESTORATION: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(kind="ordered_list", label="Stages:", default=""),
    Control(
        kind="choice",
        label="Mode:",
        choices=("declip", "decrackle", "wowflutter", "dereverb"),
        default="declip",
    ),
    Control(
        kind="slider",
        label="Clipping threshold:",
        bounds=(0.5, 1.0),
        step=0.01,
        default=0.98,
        value_text="",
    ),
    Control(
        kind="slider",
        label="Max plateau width (ms):",
        bounds=(1.0, 100.0),
        step=1.0,
        default=50.0,
        value_text="",
    ),
    Control(
        kind="slider",
        label="Click ratio over median:",
        bounds=(2.0, 10.0),
        step=0.1,
        default=4.0,
        value_text="",
    ),
    Control(
        kind="slider",
        label="Max click width (ms):",
        bounds=(1.0, 20.0),
        step=0.5,
        default=2.0,
        value_text="",
    ),
    Control(
        kind="slider",
        label="Minimum drift (cents):",
        bounds=(0.5, 20.0),
        step=0.5,
        default=3.0,
        value_text="",
    ),
    Control(
        kind="slider",
        label="Reverb time (s):",
        bounds=(0.2, 2.0),
        step=0.1,
        default=0.6,
        value_text="",
    ),
)


#: The canonical Spectral Repair contract from the plan's W4-2 row.
EXPECTED_SPECTRAL_REPAIR: tuple[Control, ...] = (
    Control(
        kind="choice",
        label="Operation:",
        choices=("attenuate", "heal"),
        default="attenuate",
    ),
    Control(kind="text", label="Band (Hz):", default="50-60"),
    Control(kind="text", label="Time (s):", default="0"),
    Control(kind="text", label="Time (s):", default="0"),
    Control(
        kind="slider",
        label="Attenuation (dB):",
        bounds=(-60.0, -1.0),
        step=1.0,
        default=-12.0,
    ),
    Control(
        kind="choice",
        label="Heal method:",
        choices=("interpolate", "spectral", "harmonic"),
        default="interpolate",
    ),
    Control(
        kind="slider",
        label="FFT size (samples):",
        bounds=(256.0, 16384.0),
        step=256.0,
        default=2048.0,
    ),
)


#: The canonical Tag Field Updater contract from the plan's W4-3 row.
TAG_FIELD_UPDATER_DEFAULT_PATTERNS = "\n".join(DEFAULT_PATTERNS)
EXPECTED_TAG_FIELD_UPDATER: tuple[Control, ...] = (
    Control(kind="choice", label="Rule template:", choices=(), default=""),
    Control(kind="choice", label="Saved group:", choices=(), default=""),
    Control(kind="switch", label="Tag from filenames", default=False),
    Control(
        kind="multiline",
        label="Filename patterns:",
        default=TAG_FIELD_UPDATER_DEFAULT_PATTERNS,
    ),
    Control(kind="switch", label="Only fill blank tags", default=True),
)


#: The canonical Audio Joiner contract from the plan's W4-4 row.
EXPECTED_AUDIO_JOINER: tuple[Control, ...] = (
    Control(kind="ordered_list", label="Segments:", default=""),
    Control(kind="folder", label="Output file (optional):", default=""),
    Control(
        kind="slider",
        label="Gap (ms):",
        bounds=(0.0, 10000.0),
        step=100.0,
        default=0.0,
    ),
    Control(
        kind="slider",
        label="Crossfade (ms):",
        bounds=(0.0, 10000.0),
        step=100.0,
        default=0.0,
    ),
    Control(
        kind="switch",
        label="Stream-copy when every segment already matches the first file",
        default=True,
    ),
)


#: The canonical Stem Separator contract from the plan's W4-5 row.
EXPECTED_STEM_SEPARATOR: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(kind="folder", label="Stem output folder:", default=""),
    Control(
        kind="choice",
        label="Format:",
        choices=tuple(OUTPUT_FORMATS),
        default="wav",
    ),
    Control(
        kind="choice",
        label="Bit depth:",
        choices=tuple(BIT_DEPTH_CHOICES),
        default="16",
    ),
    Control(
        kind="choice",
        label="Sample rate:",
        choices=tuple(SAMPLE_RATE_CHOICES),
        default="model",
    ),
    Control(
        kind="choice",
        label="Demucs model:",
        choices=tuple(MODEL_CHOICES),
        default="htdemucs",
    ),
    Control(
        kind="choice",
        label="Device:",
        choices=("auto", "cpu", "cuda"),
        default="auto",
    ),
    Control(
        kind="switch",
        label="Two stems: vocals and instrumental",
        default=False,
    ),
    Control(kind="switch", label="Vocals", default=True),
    Control(kind="switch", label="Drums", default=True),
    Control(kind="switch", label="Bass", default=True),
    Control(kind="switch", label="Other", default=True),
    Control(kind="switch", label="Guitar", default=True),
    Control(kind="switch", label="Piano", default=True),
    Control(kind="switch", label="Also write the mix", default=False),
)


#: The canonical Waveform Editor contract from the plan's W4-6 row.
EXPECTED_WAVEFORM_EDITOR: tuple[Control, ...] = (
    Control(kind="text", label="Edit script:", default=""),
    Control(
        kind="switch",
        label="Rewrite source files in place",
        default=False,
    ),
    Control(kind="folder", label="Output folder (optional):", default=""),
    Control(
        kind="choice",
        label="Output format:",
        choices=("auto", "wav", "flac"),
        default="auto",
    ),
)


#: The canonical Spectral Viewer contract from the plan's W4-7 row.
EXPECTED_SPECTRAL_VIEWER: tuple[Control, ...] = (
    Control(kind="folder", label="Export folder (optional):", default=""),
    Control(kind="text", label="Time (s):", default="0"),
    Control(kind="text", label="Time (s):", default="0"),
    Control(kind="text", label="Max frequency (Hz):", default="0"),
    Control(
        kind="slider",
        label="Colour range (dB):",
        bounds=(10.0, 140.0),
        step=5.0,
        default=80.0,
    ),
    Control(
        kind="slider",
        label="FFT size (samples):",
        bounds=(256.0, 16384.0),
        step=256.0,
        default=2048.0,
    ),
    Control(
        kind="choice",
        label="Colour map:",
        choices=("magma", "inferno", "viridis", "plasma", "gray"),
        default="magma",
    ),
)


#: Shared Duplicate Finder hint captions shown on both surfaces.
DUPLICATE_FINDER_HINT = DUPLICATE_LABELS["quarantine"]
DUPLICATE_FINDER_DELETE_HINT = DUPLICATE_LABELS["delete"]
DUPLICATE_FINDER_QUARANTINE_HINT = duplicate_parameters.QUARANTINE_HINT

#: The canonical Duplicate Finder contract from the plan's W4-8 row.
EXPECTED_DUPLICATE_FINDER: tuple[Control, ...] = (
    Control(
        kind="choice",
        label="Exact matching:",
        choices=("off", "only", "also"),
        default="off",
    ),
    Control(
        kind="slider",
        label="Similarity threshold:",
        bounds=(0.02, 0.4),
        step=0.01,
        default=0.1,
    ),
    Control(
        kind="choice",
        label="On duplicate:",
        choices=("quarantine", "delete", "asx-stub"),
        default="quarantine",
    ),
    Control(kind="folder", label="Quarantine folder:", default=""),
)


#: The canonical Library Statistics contract from the plan's W4-9 row.
EXPECTED_LIBRARY_STATS: tuple[Control, ...] = (
    Control(
        kind="choice",
        label="Scan Mode:",
        choices=("Incremental Scan", "Full Scan", "Direct Scan"),
        default="Incremental Scan",
    ),
    Control(kind="folder", label="Export CSV (optional):", default=""),
    Control(kind="folder", label="Export JSON (optional):", default=""),
    Control(kind="folder", label="Export M3U (optional):", default=""),
    Control(kind="folder", label="Export HTML (optional):", default=""),
    Control(kind="folder", label="Export Rekordbox XML (optional):", default=""),
    Control(kind="switch", label="Camelot column", default=False),
)


#: The canonical Artwork Extractor contract from the plan's W4-10 row.
EXPECTED_ARTWORK: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
    Control(kind="text", label="Sidecar name:", default="cover"),
    Control(kind="switch", label="Replace an existing sidecar", default=False),
)


#: The canonical ASX Playlist Extractor contract from the plan's W4-14 row.
EXPECTED_ASX: tuple[Control, ...] = (
    Control(kind="switch", label="Include subfolders", default=False),
)


#: The canonical CUE Sheet Generator contract from the plan's W4-11 row.
EXPECTED_CUE_SHEET: tuple[Control, ...] = (
    Control(kind="folder", label="Sheet file (optional):", default=""),
    Control(kind="text", label="Album title:", default=""),
    Control(kind="text", label="Album artist:", default=""),
)


#: The canonical Pitch / Time contract from the plan's W4-12 row.
EXPECTED_PITCH_TIME: tuple[Control, ...] = (
    Control(
        kind="choice",
        label="Change:",
        choices=("Tempo", "Pitch"),
        default="tempo",
    ),
    Control(
        kind="slider",
        label="Tempo rate (factor):",
        bounds=(0.25, 4.0),
        step=0.05,
        default=1.0,
    ),
    Control(
        kind="slider",
        label="Pitch shift (semitones):",
        bounds=(-24.0, 24.0),
        step=0.1,
        default=0.0,
    ),
)


#: The canonical Music Format Converter contract from the plan's W2-5 row.
EXPECTED_MUSIC_FORMAT_CONVERTER: tuple[Control, ...] = (
    Control(kind="folder", label="Output Directory:", default=""),
    Control(
        kind="choice",
        label="Output Format:",
        choices=tuple(ALL_OUTPUT_FORMATS),
        default="mp3",
    ),
    Control(
        kind="choice",
        label="If Output Exists:",
        choices=("ask", "replace", "skip", "rename"),
        default="ask",
    ),
    Control(kind="switch", label="Stream copy (remux, no re-encode)", default=False),
    Control(
        kind="choice",
        label="Quality Preset:",
        choices=("highest", "high", "medium", "low"),
        default="highest",
    ),
    Control(
        kind="choice",
        label="Rate Mode:",
        choices=("auto", "vbr", "cbr"),
        default="auto",
    ),
    Control(kind="text", label="Bitrate (kbps):", default=""),
    Control(
        kind="slider",
        label="Sample Rate:",
        bounds=(0.0, 6.0),
        step=1.0,
        default=0.0,
        value_text="source",
    ),
    Control(
        kind="choice",
        label="Resampler:",
        choices=("soxr", "swr"),
        default="soxr",
    ),
    Control(
        kind="slider",
        label="Bit Depth:",
        bounds=(0.0, 4.0),
        step=1.0,
        default=0.0,
        value_text="auto",
    ),
    Control(
        kind="switch",
        label="Delete original files after successful conversion",
        default=False,
    ),
    Control(
        kind="switch",
        label="Normalize MP3 output to target loudness",
        default=False,
    ),
    Control(
        kind="slider",
        label="Target Loudness (LUFS):",
        bounds=(-40.0, -5.0),
        step=0.5,
        default=-16.0,
    ),
    Control(
        kind="switch",
        label="Apply TPDF dither when reducing bit depth",
        default=True,
    ),
)

#: The card keeps the window contract except for the named overwrite exception.
EXPECTED_MUSIC_FORMAT_CONVERTER_CARD: tuple[Control, ...] = tuple(
    Control(
        kind=control.kind,
        label=control.label,
        choices=("replace", "skip", "rename")
        if control.label == "If Output Exists:"
        else control.choices,
        bounds=control.bounds,
        step=control.step,
        default="replace" if control.label == "If Output Exists:" else control.default,
        value_text=control.value_text,
    )
    for control in EXPECTED_MUSIC_FORMAT_CONVERTER
)


@dataclass(frozen=True)
class ParityException:
    """One named, reasoned difference between a window and its card."""

    surface: str
    label: str
    difference: str
    reason: str


#: Every declared difference between a live surface's window and card.
PARITY_EXCEPTIONS: tuple[ParityException, ...] = (
    ParityException(
        surface="Music Format Converter",
        label="If Output Exists:",
        difference=(
            "The window offers Ask, Replace, Skip and Rename with Ask as the "
            "default; the card offers Replace, Skip and Rename with Replace "
            "as the default."
        ),
        reason=(
            "A batch cannot prompt; the window's Ask rule is GUI-only (audit §5.5)."
        ),
    ),
)


def _values(widget: ttk.Combobox) -> tuple[str, ...]:
    """Return a combobox's values as a tuple of strings."""
    raw: Any = widget.cget("values")
    if isinstance(raw, str):
        return tuple(str(item) for item in widget.tk.splitlist(raw))
    return tuple(str(item) for item in raw)


def _row_label(widget: tk.Widget, levels: int = 1) -> str:
    """Return the first non-empty label text in the control's row frame.

    A combobox sits directly in its row, so one level up is the row.  A slider
    sits inside its track and block frames, so three levels up is the row; the
    range caption beside the track is never mistaken for the row label.
    """
    node: tk.Misc = widget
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


def _is_slider_value_box(widget: tk.Widget) -> bool:
    """Return whether *widget* sits in a slider block that holds a Scale."""
    parent = widget.master
    if parent is None:
        return False
    for sibling in parent.winfo_children():
        if sibling is widget:
            continue
        if isinstance(sibling, tk.Scale):
            return True
        if isinstance(sibling, tk.Frame) and any(
            isinstance(child, tk.Scale) for child in sibling.winfo_children()
        ):
            return True
    return False


def _slider_value_text(widget: tk.Scale) -> str:
    """Return the text a slider block prints above its track, or ``""``.

    A numeric slider prints an editable Entry box; a choice slider prints a
    Label bound to the variable holding the chosen label.  Only the latter
    names a value the parity contract compares.
    """
    block = widget.master.master
    first = block.winfo_children()[0] if block is not None else None
    if isinstance(first, tk.Label):
        var_name = str(first.cget("textvariable"))
        if var_name:
            return str(first.getvar(var_name))
        return str(first.cget("text"))
    return ""


def _radio_group_control(group: list[tk.Radiobutton]) -> Control:
    """Read a radio group as one choice control using its stored ids."""
    first = group[0]
    variable = str(first.cget("variable"))
    return Control(
        kind="choice",
        label=_row_label(first),
        choices=tuple(str(button.cget("text")) for button in group),
        default=str(first.getvar(variable)),
    )


def _controls(root_widget: tk.Misc) -> list[Control]:
    """Read a surface's parameter controls in creation order."""
    found: list[Control] = []

    def walk(widget: tk.Misc) -> None:
        if isinstance(widget, DriverControlsPanel):
            return
        children = widget.winfo_children()
        radio_groups: dict[str, list[tk.Radiobutton]] = {}
        for child in children:
            if isinstance(child, tk.Radiobutton):
                variable = str(child.cget("variable"))
                radio_groups.setdefault(variable, []).append(child)
        grouped: set[int] = set()
        for group in radio_groups.values():
            if len(group) < 2:
                continue
            found.append(_radio_group_control(group))
            grouped.update(id(button) for button in group)
        if isinstance(widget, tk.Checkbutton):
            text = str(widget.cget("text"))
            if text:
                variable = str(widget.cget("variable"))
                value = widget.getvar(variable)
                found.append(Control(kind="switch", label=text, default=bool(value)))
        elif isinstance(widget, ttk.Combobox):
            if _row_label(widget) == "Presets:":
                return
            found.append(
                Control(
                    kind="choice",
                    label=_row_label(widget),
                    choices=_values(widget),
                    default=str(widget.get()),
                )
            )
        elif isinstance(widget, tk.Scale):
            found.append(
                Control(
                    kind="slider",
                    label=_row_label(widget, levels=3),
                    bounds=(
                        float(widget.cget("from")),
                        float(widget.cget("to")),
                    ),
                    step=float(widget.cget("resolution")),
                    default=float(widget.get()),
                    value_text=_slider_value_text(widget),
                )
            )
        elif isinstance(widget, tk.Listbox):
            items = [str(widget.get(index)) for index in range(widget.size())]
            found.append(
                Control(
                    kind="ordered_list",
                    label=_row_label(widget),
                    default=",".join(items),
                )
            )
        elif isinstance(widget, tk.Text):
            found.append(
                Control(
                    kind="multiline",
                    label=_row_label(widget),
                    default=widget.get("1.0", "end-1c"),
                )
            )
        elif isinstance(widget, (tk.Entry, ttk.Entry)):
            if not _is_slider_value_box(widget):
                parent = widget.master
                siblings = [] if parent is None else parent.winfo_children()
                is_folder = any(
                    isinstance(child, tk.Button) and str(child.cget("text")) == "Browse"
                    for child in siblings
                )
                found.append(
                    Control(
                        kind="folder" if is_folder else "text",
                        label=_row_label(widget),
                        default=str(widget.get()),
                    )
                )
        for child in children:
            if id(child) in grouped:
                continue
            walk(child)

    # A full window also builds its Processing and Results tabs; the parameter
    # contract is the Setup tab's controls, so read only the first tab when
    # the window has a notebook.
    start: tk.Misc = root_widget
    notebooks = [
        widget
        for widget in _all_descendants(root_widget)
        if isinstance(widget, ttk.Notebook)
    ]
    if notebooks:
        tabs = notebooks[0].tabs()
        if tabs:
            first_tab = notebooks[0].nametowidget(tabs[0])
            if isinstance(first_tab, tk.Misc):
                start = first_tab
    walk(start)
    return found


def _all_descendants(widget: tk.Misc) -> list[tk.Misc]:
    """Return every widget under *widget*, depth first."""
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        found.append(child)
        found.extend(_all_descendants(child))
    return found


@pytest.fixture()
def isolated_preferences(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Keep preference reads and writes away from the developer's config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


def _build_window(parent: tk.Frame, monkeypatch: pytest.MonkeyPatch) -> tk.Toplevel:
    """Build the Channel Tools window into a Toplevel below *parent*."""
    monkeypatch.setattr(sys, "argv", ["channel_tools"])
    top = tk.Toplevel(parent)
    top.withdraw()
    ChannelToolsApp(
        top,
        operation="mono_mean",
        width="100",
        source_channel="left",
        invert_target="both",
        recursive=False,
    )
    return top


def _build_card(parent: tk.Frame) -> None:
    """Build the Channel Tools card with the state it reads."""
    state = SimpleNamespace(
        module_toggles={"channel_tools": tk.BooleanVar(master=parent, value=True)},
        channel_tools_recursive=tk.BooleanVar(master=parent, value=False),
        channel_tools_operation=tk.StringVar(master=parent, value="mono_mean"),
        channel_tools_width=tk.StringVar(master=parent, value="100"),
        channel_tools_source_channel=tk.StringVar(master=parent, value="left"),
        channel_tools_invert=tk.StringVar(master=parent, value="both"),
    )
    frame = tk.Frame(parent)
    frame.pack()
    channel_tools_card.build(frame, state)  # type: ignore[arg-type]


def _build_track_splitter_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Track Splitter window into a Toplevel below *parent*."""
    from track_splitter.app import TrackSplitterApp

    monkeypatch.setattr(sys, "argv", ["track_splitter"])
    top = tk.Toplevel(parent)
    top.withdraw()
    TrackSplitterApp(top)
    return top


def _build_track_splitter_card(parent: tk.Frame) -> None:
    """Build the Track Splitter card with the state it reads."""
    from master_driver.ui.cards import track_splitter_card

    toggle = tk.BooleanVar(master=parent, value=True)
    state = SimpleNamespace(
        module_toggles={"track_splitter": toggle},
        track_splitter_toggle=toggle,
        track_splitter_output_dir=tk.StringVar(master=parent, value=""),
        track_splitter_min_silence=tk.StringVar(master=parent, value="700"),
        track_splitter_silence_db=tk.StringVar(master=parent, value="-45"),
        track_splitter_min_track=tk.StringVar(master=parent, value="5000"),
        track_splitter_boundary=tk.StringVar(master=parent, value="midpoint"),
        track_splitter_naming=tk.StringVar(
            master=parent, value="{track:02d} - {title}"
        ),
        track_splitter_cue=tk.BooleanVar(master=parent, value=True),
    )
    frame = tk.Frame(parent)
    frame.pack()
    track_splitter_card.build(frame, state)  # type: ignore[arg-type]


class TestRegistry:
    """The registry covers every audited surface and every exception is named."""

    def test_it_covers_all_33_surfaces(self) -> None:
        assert len(SURFACES) == 33
        assert len({surface.name for surface in SURFACES}) == 33

    def test_live_surfaces_are_the_pilot_and_completed_waves(self) -> None:
        live = [
            surface.name for surface in SURFACES if surface.status in {"pilot", "live"}
        ]
        assert live == [
            "Metadata Scrubber",
            "Audio Fingerprinter",
            "ReplayGain Analyzer",
            "Album Genre Tagger",
            "Genre Sync",
            "Album Art Sync",
            "BPM Analyzer",
            "Tempo Analyzer",
            "Key Detector",
            "Mood Analyzer",
            "Lyrics Manager",
            "Album Art Normalizer",
            "Artwork Extractor",
            "ASX Playlist Extractor",
            "CD Ripper",
            "Music Format Converter",
            "CUE Sheet Generator",
            "Channel Tools",
            "Library Statistics Dashboard",
            "Spectral Viewer",
            "Duplicate Finder",
            "Restoration (Declip)",
            "Spectral Repair",
            "Tag-Based File Reorganizer",
            "Tag Editor",
            "Tag Field Updater",
            "Track Splitter",
            "Audio Joiner",
            "Pitch / Time",
            "Stem Separator",
            "Waveform Editor",
            "Audio Refinery",
        ]

    def test_every_named_exception_is_live_and_gives_a_reason(self) -> None:
        live = {surface.name for surface in SURFACES if surface.status == "live"}
        assert PARITY_EXCEPTIONS
        for exception in PARITY_EXCEPTIONS:
            assert exception.surface in live
            assert exception.label
            assert exception.difference
            assert len(exception.reason) >= 20, exception.reason

    def test_only_the_declared_overwrite_exception_differs(self) -> None:
        differences = [
            (window, card)
            for window, card in zip(
                EXPECTED_MUSIC_FORMAT_CONVERTER,
                EXPECTED_MUSIC_FORMAT_CONVERTER_CARD,
                strict=True,
            )
            if window != card
        ]
        assert len(differences) == 1
        window, card = differences[0]
        assert (window.label, card.label) == ("If Output Exists:", "If Output Exists:")
        declared = [
            exception
            for exception in PARITY_EXCEPTIONS
            if exception.surface == "Music Format Converter"
        ]
        assert [exception.label for exception in declared] == [window.label]
        assert window.default == "ask" and card.default == "replace"
        assert window.choices == ("ask", "replace", "skip", "rename")
        assert card.choices == ("replace", "skip", "rename")

    def test_every_deferred_surface_has_a_reason_and_an_audit_reference(
        self,
    ) -> None:
        for surface in SURFACES:
            assert surface.audit.startswith("§"), surface.name
            if surface.status == "deferred":
                assert surface.reason.strip(), surface.name


def _build_metadata_scrubber_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Metadata Scrubber window under the shared test parent."""
    from metadata_scrubber.app import MetadataScrubberApp

    monkeypatch.setattr(sys, "argv", ["metadata_scrubber"])
    top = tk.Toplevel(parent)
    top.withdraw()
    MetadataScrubberApp(top)
    return top


def _build_metadata_scrubber_card(parent: tk.Frame) -> None:
    """Build the Metadata Scrubber card with the state it reads."""
    from master_driver.ui.cards import scrubber_card

    state = SimpleNamespace(
        module_toggles={"scrubber": tk.BooleanVar(master=parent, value=True)},
        scrubber_recursive=tk.BooleanVar(master=parent, value=False),
        scrubber_preserve_lyrics=tk.BooleanVar(master=parent, value=True),
        scrubber_preserve_album_artist=tk.BooleanVar(master=parent, value=True),
        scrubber_preserve_embedded_art=tk.BooleanVar(master=parent, value=True),
    )
    frame = tk.Frame(parent)
    frame.pack()
    scrubber_card.build(frame, state)  # type: ignore[arg-type]


class TestMetadataScrubberParity:
    """W3-1: the Metadata Scrubber window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from metadata_scrubber.core import parameters as scrubber_parameters

        specs = scrubber_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_METADATA_SCRUBBER
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_METADATA_SCRUBBER
        ]
        assert [spec.default for spec in specs] == [
            control.default for control in EXPECTED_METADATA_SCRUBBER
        ]
        assert [spec.display_values() for spec in specs] == [
            control.choices for control in EXPECTED_METADATA_SCRUBBER
        ]
        assert [spec.saved_key for spec in specs] == [
            "metadata_scrubber_recursive",
            "metadata_scrubber_preserve_lyrics",
            "metadata_scrubber_preserve_album_artist",
            "metadata_scrubber_preserve_embedded_art",
        ]
        assert scrubber_parameters.EXTERNAL_CARD_SETTINGS == (
            "scrubber_recursive",
            "scrubber_preserve_lyrics",
            "scrubber_preserve_album_artist",
            "scrubber_preserve_embedded_art",
        )
        assert scrubber_parameters.CARD_SETTING_ALIASES == {
            "scrubber_recursive": "metadata_scrubber_recursive",
            "scrubber_preserve_lyrics": "metadata_scrubber_preserve_lyrics",
            "scrubber_preserve_album_artist": (
                "metadata_scrubber_preserve_album_artist"
            ),
            "scrubber_preserve_embedded_art": (
                "metadata_scrubber_preserve_embedded_art"
            ),
        }
        assert scrubber_parameters.KEPT_TAGS_KEY == "metadata_scrubber_kept_tags"
        assert scrubber_parameters.KEPT_TAGS_LABEL == (
            "Select Custom Tags to Preserve:"
        )
        assert scrubber_parameters.CUSTOM_TAGS_CARD_NOTE == (
            "Note: Custom tags are chosen in the Metadata Scrubber window's "
            "tag checklist."
        )

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from metadata_scrubber.cli import scrub
        from metadata_scrubber.core import parameters as scrubber_parameters
        from metadata_scrubber.utils.cli_args import ScrubberArgs

        args = ScrubberArgs()
        click_defaults = {param.name: param.default for param in scrub.params}
        for spec in scrubber_parameters.PARAMETERS:
            assert getattr(args, spec.key) is spec.default
            assert click_defaults[spec.key] is spec.default

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_metadata_scrubber_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_METADATA_SCRUBBER)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_metadata_scrubber_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_METADATA_SCRUBBER)

    def test_the_card_states_that_custom_tags_are_chosen_in_the_window(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        from metadata_scrubber.core import parameters as scrubber_parameters

        _build_metadata_scrubber_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert scrubber_parameters.CUSTOM_TAGS_CARD_NOTE in _label_texts(card)


def _build_replaygain_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the ReplayGain Analyzer window under the shared test parent."""
    from replaygain_analyzer.app import ReplayGainAnalyzerApp

    monkeypatch.setattr(sys, "argv", ["replaygain_analyzer"])
    top = tk.Toplevel(parent)
    top.withdraw()
    ReplayGainAnalyzerApp(top)
    return top


def _build_replaygain_card(parent: tk.Frame) -> None:
    """Build the ReplayGain Analyzer card with the state it reads."""
    from master_driver.ui.cards import replaygain_card

    state = SimpleNamespace(
        module_toggles={"replaygain": tk.BooleanVar(master=parent, value=True)},
        rg_recursive=tk.BooleanVar(master=parent, value=False),
        rg_lufs=tk.StringVar(master=parent, value="-16.0"),
        rg_tag_mode=tk.StringVar(master=parent, value="auto"),
        rg_apply_gain=tk.BooleanVar(master=parent, value=False),
    )
    frame = tk.Frame(parent)
    frame.pack()
    replaygain_card.build(frame, state)  # type: ignore[arg-type]


class TestReplayGainParity:
    """W3-2: the ReplayGain window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from replaygain_analyzer.core import parameters as rg_parameters

        specs = rg_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_REPLAYGAIN
        ]
        assert [spec.kind for spec in specs] == [
            "switch",
            "choice_slider",
            "choice",
            "switch",
        ]
        assert [spec.saved_key for spec in specs] == [
            "replaygain_recursive",
            "replaygain_target_lufs",
            "replaygain_tag_mode",
            "replaygain_apply_gain",
        ]
        assert specs[1].display_values() == (
            "-12.0",
            "-14.0",
            "-16.0",
            "-18.0",
            "-23.0",
        )
        assert specs[1].stored_values() == specs[1].display_values()
        assert specs[1].default == "-16.0"
        assert specs[2].display_values() == ("Auto", "ReplayGain", "R128")
        assert specs[2].stored_values() == ("auto", "replaygain", "r128")
        assert specs[2].default == "auto"
        assert rg_parameters.TARGET_LUFS_RANGE_TEXT == "-23 to -12"
        assert rg_parameters.EXTERNAL_CARD_SETTINGS == (
            "rg_recursive",
            "rg_lufs",
            "rg_tag_mode",
            "rg_apply_gain",
        )
        assert rg_parameters.CARD_SETTING_ALIASES == {
            "rg_recursive": "replaygain_recursive",
            "rg_lufs": "replaygain_target_lufs",
            "rg_tag_mode": "replaygain_tag_mode",
            "rg_apply_gain": "replaygain_apply_gain",
        }

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from replaygain_analyzer.cli import replaygain
        from replaygain_analyzer.core import parameters as rg_parameters
        from replaygain_analyzer.utils.cli_args import ReplayGainArgs

        args = ReplayGainArgs()
        assert args.target_lufs == float(rg_parameters.TARGET_LUFS.default)
        assert args.recursive is rg_parameters.RECURSIVE.default
        assert args.tag_mode == rg_parameters.TAG_MODE.default
        assert args.apply_lossless_gain is rg_parameters.APPLY_GAIN.default
        click_defaults = {param.name: param.default for param in replaygain.params}
        assert click_defaults["target_lufs"] == float(rg_parameters.TARGET_LUFS.default)
        assert click_defaults["recursive"] is rg_parameters.RECURSIVE.default
        assert click_defaults["tag_mode"] == rg_parameters.TAG_MODE.default
        assert click_defaults["apply_gain"] is rg_parameters.APPLY_GAIN.default
        tag_param = next(
            param for param in replaygain.params if param.name == "tag_mode"
        )
        assert tuple(tag_param.type.choices) == rg_parameters.TAG_MODE.stored_values()

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_replaygain_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_REPLAYGAIN)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_replaygain_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_REPLAYGAIN)


def _build_album_genre_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Album Genre Tagger window under the shared test parent."""
    from album_genre_tagger.app import GenreConsolidatorApp

    monkeypatch.setattr(sys, "argv", ["album_genre_tagger"])
    top = tk.Toplevel(parent)
    top.withdraw()
    GenreConsolidatorApp(top)
    return top


def _build_album_genre_card(parent: tk.Frame) -> None:
    """Build the Album Genre Tagger card with the state it reads."""
    from master_driver.ui.cards import album_genre_card

    state = SimpleNamespace(
        module_toggles={"album_genre": tk.BooleanVar(master=parent, value=True)},
        album_genre_recursive=tk.BooleanVar(master=parent, value=False),
        album_genre_coverage=tk.StringVar(master=parent, value="50"),
    )
    frame = tk.Frame(parent)
    frame.pack()
    album_genre_card.build(frame, state)  # type: ignore[arg-type]


class TestAlbumGenreParity:
    """W3-3: the Album Genre Tagger window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from album_genre_tagger.core import parameters as genre_parameters

        specs = genre_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_ALBUM_GENRE
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_ALBUM_GENRE
        ]
        assert [spec.default for spec in specs] == [
            control.default for control in EXPECTED_ALBUM_GENRE
        ]
        assert [spec.display_values() for spec in specs] == [
            control.choices for control in EXPECTED_ALBUM_GENRE
        ]
        assert [spec.saved_key for spec in specs] == [
            "album_genre_recursive",
            "album_genre_coverage",
        ]
        assert genre_parameters.MIN_COVERAGE.minimum == 0
        assert genre_parameters.MIN_COVERAGE.maximum == 100
        assert genre_parameters.MIN_COVERAGE.step == 1
        assert genre_parameters.EXTERNAL_CARD_SETTINGS == (
            "album_genre_recursive",
            "album_genre_coverage",
        )
        assert genre_parameters.CARD_SETTING_ALIASES == {
            "album_genre_recursive": "album_genre_recursive",
            "album_genre_coverage": "album_genre_coverage",
        }

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from album_genre_tagger.cli import album_genre
        from album_genre_tagger.core import parameters as genre_parameters
        from album_genre_tagger.utils.cli_args import GenreTaggerArgs

        args = GenreTaggerArgs()
        assert args.min_coverage == int(genre_parameters.MIN_COVERAGE.default)
        assert args.recursive is bool(genre_parameters.RECURSIVE.default)
        click_defaults = {param.name: param.default for param in album_genre.params}
        assert click_defaults["coverage"] == int(genre_parameters.MIN_COVERAGE.default)
        assert click_defaults["recursive"] is bool(genre_parameters.RECURSIVE.default)
        coverage_param = next(
            param for param in album_genre.params if param.name == "coverage"
        )
        assert coverage_param.type.min == genre_parameters.MIN_COVERAGE.minimum
        assert coverage_param.type.max == genre_parameters.MIN_COVERAGE.maximum

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_album_genre_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_ALBUM_GENRE)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_album_genre_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_ALBUM_GENRE)


def _build_album_art_sync_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Album Art Sync window under the shared test parent."""
    from album_art_sync import app as album_art_app
    from album_art_sync.app import AudioSuiteV6

    monkeypatch.setattr(album_art_app, "load_config", lambda: {"fanart": {}})
    monkeypatch.setattr(
        album_art_app.AudioSuiteV6, "_migrate_legacy_presets", lambda self: None
    )
    monkeypatch.setattr(sys, "argv", ["album_art_sync"])
    top = tk.Toplevel(parent)
    top.withdraw()
    AudioSuiteV6(top)
    return top


def _build_album_art_sync_card(parent: tk.Frame) -> None:
    """Build the Album Art Sync card with the state it reads."""
    from master_driver.ui.cards import art_card

    toggle = tk.BooleanVar(master=parent, value=True)
    state = SimpleNamespace(
        module_toggles={"art": toggle},
        art_res=tk.StringVar(master=parent, value="800"),
        art_min_dim=tk.StringVar(master=parent, value="500"),
        art_match_threshold=tk.StringVar(master=parent, value="0.85"),
        art_purge=tk.BooleanVar(master=parent, value=True),
        art_sync_recursive=tk.BooleanVar(master=parent, value=False),
    )
    frame = tk.Frame(parent)
    frame.pack()
    art_card.build(frame, state)  # type: ignore[arg-type]


class TestAlbumArtSyncParity:
    """W3-4: the Album Art Sync window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from album_art_sync.core import parameters as art_parameters

        specs = art_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_ALBUM_ART_SYNC
        ]
        assert [spec.kind for spec in specs] == [
            "switch",
            "choice_slider",
            "choice_slider",
            "choice_slider",
            "switch",
        ]
        assert [spec.default for spec in specs] == [
            False,
            "800",
            "500",
            "0.85",
            True,
        ]
        assert [spec.display_values() for spec in specs] == [
            (),
            ("600", "800", "1000", "1200"),
            ("200", "300", "400", "500", "600", "800", "1000"),
            ("0.50", "0.60", "0.70", "0.80", "0.85", "0.90", "0.95", "1.00"),
            (),
        ]
        assert [spec.saved_key for spec in specs] == [
            "album_art_sync_recursive",
            "album_art_sync_embed_size",
            "album_art_sync_min_dimension",
            "album_art_sync_match_threshold",
            "album_art_sync_purge",
        ]
        assert art_parameters.EMBED_SIZE_RANGE_TEXT == "600 to 1200 px"
        assert art_parameters.MIN_DIMENSION_FLOOR == 200
        assert art_parameters.MIN_DIMENSION_CEILING == 2000
        assert art_parameters.MATCH_THRESHOLD_FLOOR == 0.0
        assert art_parameters.MATCH_THRESHOLD_CEILING == 1.0
        assert art_parameters.EXTERNAL_CARD_SETTINGS == (
            "art_sync_recursive",
            "art_res",
            "art_min_dim",
            "art_match_threshold",
            "art_purge",
        )
        assert art_parameters.CARD_SETTING_ALIASES == {
            "art_sync_recursive": "album_art_sync_recursive",
            "art_res": "album_art_sync_embed_size",
            "art_min_dim": "album_art_sync_min_dimension",
            "art_match_threshold": "album_art_sync_match_threshold",
            "art_purge": "album_art_sync_purge",
        }

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from album_art_sync.cli import album_art
        from album_art_sync.core import parameters as art_parameters
        from album_art_sync.utils.cli_args import ArtArgs

        args = ArtArgs()
        assert args.embed_size == str(art_parameters.EMBED_SIZE.default)
        assert args.purge is bool(art_parameters.PURGE.default)
        assert args.min_art_dimension == int(art_parameters.MIN_DIMENSION.default)
        assert args.album_match_threshold == float(
            art_parameters.MATCH_THRESHOLD.default
        )
        assert args.recursive is bool(art_parameters.RECURSIVE.default)
        click_defaults = {param.name: param.default for param in album_art.params}
        assert click_defaults["size"] == int(art_parameters.EMBED_SIZE.default)
        assert click_defaults["purge"] is bool(art_parameters.PURGE.default)
        assert click_defaults["min_dimension"] == int(
            art_parameters.MIN_DIMENSION.default
        )
        assert click_defaults["match_threshold"] == float(
            art_parameters.MATCH_THRESHOLD.default
        )
        assert click_defaults["recursive"] is bool(art_parameters.RECURSIVE.default)

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_album_art_sync_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_ALBUM_ART_SYNC)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_album_art_sync_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_ALBUM_ART_SYNC)


def _build_bpm_window(parent: tk.Frame, monkeypatch: pytest.MonkeyPatch) -> tk.Toplevel:
    """Build the BPM Analyzer window under the shared test parent."""
    from bpm_analyzer.app import BPMAnalyzerApp

    monkeypatch.setattr(sys, "argv", ["bpm_analyzer"])
    top = tk.Toplevel(parent)
    top.withdraw()
    BPMAnalyzerApp(top)
    return top


def _build_bpm_card(parent: tk.Frame) -> None:
    """Build the BPM Analyzer card with the state it reads."""
    from master_driver.ui.cards import bpm_card

    toggle = tk.BooleanVar(master=parent, value=True)
    state = SimpleNamespace(
        module_toggles={"bpm": toggle},
        bpm_recursive=tk.BooleanVar(master=parent, value=False),
        bpm_range_min=tk.StringVar(master=parent, value="75"),
        bpm_range_max=tk.StringVar(master=parent, value="175"),
        bpm_duration=tk.StringVar(master=parent, value="30"),
        bpm_parallel=tk.BooleanVar(master=parent, value=False),
        bpm_workers=tk.StringVar(master=parent, value=str(default_max_workers())),
    )
    frame = tk.Frame(parent)
    frame.pack()
    bpm_card.build(frame, state)  # type: ignore[arg-type]


class TestBPMParity:
    """W3-5: the BPM Analyzer window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from bpm_analyzer.core import parameters as bpm_parameters

        specs = bpm_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_BPM
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_BPM
        ]
        assert [spec.default for spec in specs] == [
            False,
            75,
            175,
            30,
            False,
            default_max_workers(),
        ]
        assert [
            (spec.minimum, spec.maximum, spec.step)
            for spec in specs
            if spec.kind == "slider"
        ] == [(40, 300, 1), (60, 400, 1), (10, 300, 10), (1, 8, 1)]
        assert [spec.saved_key for spec in specs] == [
            "bpm_recursive",
            "bpm_min",
            "bpm_max",
            "bpm_duration",
            "bpm_parallel_mode",
            "bpm_max_workers",
        ]
        assert bpm_parameters.RANGE_LABEL == "BPM Range (Min - Max):"
        assert bpm_parameters.EXTERNAL_CARD_SETTINGS == (
            "bpm_recursive",
            "bpm_range_min",
            "bpm_range_max",
            "bpm_duration",
            "bpm_parallel",
            "bpm_workers",
        )
        assert bpm_parameters.CARD_SETTING_ALIASES == {
            "bpm_recursive": "bpm_recursive",
            "bpm_range_min": "bpm_min",
            "bpm_range_max": "bpm_max",
            "bpm_duration": "bpm_duration",
            "bpm_parallel": "bpm_parallel_mode",
            "bpm_workers": "bpm_max_workers",
        }

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from audio_suite_shared.cli_dataclasses import BPMArgs
        from bpm_analyzer.cli import bpm as bpm_command
        from bpm_analyzer.core import parameters as bpm_parameters

        args = BPMArgs()
        assert args.bpm_min == int(bpm_parameters.BPM_MIN.default)
        assert args.bpm_max == int(bpm_parameters.BPM_MAX.default)
        assert args.duration == int(bpm_parameters.DURATION.default)
        assert args.parallel_mode is bool(bpm_parameters.PARALLEL.default)
        assert args.max_workers == int(bpm_parameters.WORKERS.default)
        assert args.recursive is bool(bpm_parameters.RECURSIVE.default)
        click_defaults = {param.name: param.default for param in bpm_command.params}
        assert click_defaults["bpm_min"] == int(bpm_parameters.BPM_MIN.default)
        assert click_defaults["bpm_max"] == int(bpm_parameters.BPM_MAX.default)
        assert click_defaults["duration"] == int(bpm_parameters.DURATION.default)
        assert click_defaults["workers"] == int(bpm_parameters.WORKERS.default)
        assert click_defaults["parallel"] is bool(bpm_parameters.PARALLEL.default)
        assert click_defaults["recursive"] is bool(bpm_parameters.RECURSIVE.default)

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_bpm_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_BPM)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_bpm_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_BPM)


def _build_key_window(parent: tk.Frame, monkeypatch: pytest.MonkeyPatch) -> tk.Toplevel:
    """Build the Key Detector window under the shared test parent."""
    from key_detector.app import KeyDetectorApp

    monkeypatch.setattr(sys, "argv", ["key_detector"])
    top = tk.Toplevel(parent)
    top.withdraw()
    KeyDetectorApp(top)
    return top


def _build_key_card(parent: tk.Frame) -> None:
    """Build the Key Detector card with the state it reads."""
    from master_driver.ui.cards import key_card

    state = SimpleNamespace(
        module_toggles={"key": tk.BooleanVar(master=parent, value=True)},
        key_recursive=tk.BooleanVar(master=parent, value=False),
        key_duration=tk.StringVar(master=parent, value="90"),
        key_parallel=tk.BooleanVar(master=parent, value=False),
        key_workers=tk.StringVar(master=parent, value=str(default_max_workers())),
    )
    frame = tk.Frame(parent)
    frame.pack()
    key_card.build(frame, state)  # type: ignore[arg-type]


class TestKeyParity:
    """W3-6: the Key Detector window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from key_detector.core import parameters as key_parameters

        specs = key_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_KEY
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_KEY
        ]
        assert [spec.default for spec in specs] == [
            False,
            90,
            False,
            default_max_workers(),
        ]
        assert [
            (spec.minimum, spec.maximum, spec.step)
            for spec in specs
            if spec.kind == "slider"
        ] == [(10, 600, 10), (1, 8, 1)]
        assert [spec.saved_key for spec in specs] == [
            "key_recursive",
            "key_duration",
            "key_parallel_mode",
            "key_max_workers",
        ]
        assert key_parameters.EXTERNAL_CARD_SETTINGS == (
            "key_recursive",
            "key_duration",
            "key_parallel",
            "key_workers",
        )
        assert key_parameters.CARD_SETTING_ALIASES == {
            "key_recursive": "key_recursive",
            "key_duration": "key_duration",
            "key_parallel": "key_parallel_mode",
            "key_workers": "key_max_workers",
        }

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from key_detector.cli import key as key_command
        from key_detector.core import parameters as key_parameters
        from key_detector.utils.cli_args import KeyDetectorArgs

        args = KeyDetectorArgs()
        assert args.analysis_duration == int(key_parameters.DURATION.default)
        assert args.parallel_mode is bool(key_parameters.PARALLEL.default)
        assert args.max_workers == int(key_parameters.WORKERS.default)
        assert args.recursive is bool(key_parameters.RECURSIVE.default)
        click_defaults = {param.name: param.default for param in key_command.params}
        assert click_defaults["duration"] == int(key_parameters.DURATION.default)
        assert click_defaults["workers"] == int(key_parameters.WORKERS.default)
        assert click_defaults["parallel"] is bool(key_parameters.PARALLEL.default)
        assert click_defaults["recursive"] is bool(key_parameters.RECURSIVE.default)

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_key_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_KEY)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_key_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_KEY)


def _build_mood_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Mood Analyzer window under the shared test parent."""
    from mood_analyzer.app import MoodAnalyzerApp

    monkeypatch.setattr(sys, "argv", ["mood_analyzer"])
    top = tk.Toplevel(parent)
    top.withdraw()
    MoodAnalyzerApp(top)
    return top


def _build_mood_card(parent: tk.Frame) -> None:
    """Build the Mood Analyzer card with the state it reads."""
    from master_driver.ui.cards import mood_analyzer_card

    state = SimpleNamespace(
        module_toggles={"mood_analyzer": tk.BooleanVar(master=parent, value=True)},
        mood_recursive=tk.BooleanVar(master=parent, value=False),
        mood_duration=tk.StringVar(master=parent, value="90"),
        mood_parallel=tk.BooleanVar(master=parent, value=False),
        mood_workers=tk.StringVar(master=parent, value=str(default_max_workers())),
    )
    frame = tk.Frame(parent)
    frame.pack()
    mood_analyzer_card.build(frame, state)  # type: ignore[arg-type]


class TestMoodParity:
    """W3-7: the Mood Analyzer window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from mood_analyzer.core import parameters as mood_parameters

        specs = mood_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_MOOD
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_MOOD
        ]
        assert [spec.default for spec in specs] == [
            False,
            90,
            False,
            default_max_workers(),
        ]
        assert [
            (spec.minimum, spec.maximum, spec.step)
            for spec in specs
            if spec.kind == "slider"
        ] == [(10, 600, 10), (1, 8, 1)]
        assert [spec.saved_key for spec in specs] == [
            "mood_recursive",
            "mood_duration",
            "mood_parallel_mode",
            "mood_max_workers",
        ]
        assert mood_parameters.EXTERNAL_CARD_SETTINGS == (
            "mood_recursive",
            "mood_duration",
            "mood_parallel",
            "mood_workers",
        )
        assert mood_parameters.CARD_SETTING_ALIASES == {
            "mood_recursive": "mood_recursive",
            "mood_duration": "mood_duration",
            "mood_parallel": "mood_parallel_mode",
            "mood_workers": "mood_max_workers",
        }

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from mood_analyzer.cli import mood_analyzer as mood_command
        from mood_analyzer.core import parameters as mood_parameters
        from mood_analyzer.utils.cli_args import MoodAnalyzerArgs

        args = MoodAnalyzerArgs()
        assert args.analysis_duration == int(mood_parameters.DURATION.default)
        assert args.parallel_mode is bool(mood_parameters.PARALLEL.default)
        assert args.max_workers == int(mood_parameters.WORKERS.default)
        assert args.recursive is bool(mood_parameters.RECURSIVE.default)
        click_defaults = {param.name: param.default for param in mood_command.params}
        assert click_defaults["duration"] == int(mood_parameters.DURATION.default)
        assert click_defaults["workers"] == int(mood_parameters.WORKERS.default)
        assert click_defaults["parallel"] is bool(mood_parameters.PARALLEL.default)
        assert click_defaults["recursive"] is bool(mood_parameters.RECURSIVE.default)

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_mood_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_MOOD)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_mood_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_MOOD)


def _build_lyrics_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Lyrics Manager window under the shared test parent."""
    from lyrics_manager.app import LyricsManagerApp

    monkeypatch.setattr(sys, "argv", ["lyrics_manager"])
    top = tk.Toplevel(parent)
    top.withdraw()
    LyricsManagerApp(top)
    return top


def _build_lyrics_card(parent: tk.Frame) -> None:
    """Build the Lyrics Manager card with the state it reads."""
    from master_driver.ui.cards import lyrics_manager_card

    state = SimpleNamespace(
        module_toggles={"lyrics_manager": tk.BooleanVar(master=parent, value=True)},
        lyrics_recursive=tk.BooleanVar(master=parent, value=False),
        lyrics_provider=tk.StringVar(master=parent, value="lrclib"),
        lyrics_request_timeout=tk.StringVar(master=parent, value="10"),
        lyrics_skip_existing=tk.BooleanVar(master=parent, value=True),
        lyrics_plain_fallback=tk.BooleanVar(master=parent, value=True),
        lyrics_parallel=tk.BooleanVar(master=parent, value=False),
        lyrics_workers=tk.StringVar(master=parent, value=str(default_max_workers())),
    )
    frame = tk.Frame(parent)
    frame.pack()
    lyrics_manager_card.build(frame, state)  # type: ignore[arg-type]


class TestLyricsParity:
    """W3-8: the Lyrics Manager window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from lyrics_manager.core import parameters as lyrics_parameters

        specs = lyrics_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_LYRICS
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_LYRICS
        ]
        assert [spec.display_values() for spec in specs] == [
            control.choices for control in EXPECTED_LYRICS
        ]
        assert [spec.default for spec in specs] == [
            False,
            "lrclib",
            10.0,
            True,
            True,
            False,
            default_max_workers(),
        ]
        assert [
            (spec.minimum, spec.maximum, spec.step)
            for spec in specs
            if spec.kind == "slider"
        ] == [(1, 60, 1), (1, 8, 1)]
        assert [spec.saved_key for spec in specs] == [
            "lyrics_recursive",
            "lyrics_provider",
            "lyrics_request_timeout",
            "lyrics_skip_existing",
            "lyrics_plain_fallback",
            "lyrics_parallel_mode",
            "lyrics_max_workers",
        ]
        assert lyrics_parameters.EXTERNAL_CARD_SETTINGS == (
            "lyrics_recursive",
            "lyrics_provider",
            "lyrics_request_timeout",
            "lyrics_skip_existing",
            "lyrics_plain_fallback",
            "lyrics_parallel",
            "lyrics_workers",
        )
        assert lyrics_parameters.CARD_SETTING_ALIASES == {
            "lyrics_recursive": "lyrics_recursive",
            "lyrics_provider": "lyrics_provider",
            "lyrics_request_timeout": "lyrics_request_timeout",
            "lyrics_skip_existing": "lyrics_skip_existing",
            "lyrics_plain_fallback": "lyrics_plain_fallback",
            "lyrics_parallel": "lyrics_parallel_mode",
            "lyrics_workers": "lyrics_max_workers",
        }

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from audio_suite_shared.cli_dataclasses import LyricsArgs
        from lyrics_manager.cli import lyrics as lyrics_command
        from lyrics_manager.core import parameters as lyrics_parameters

        args = LyricsArgs()
        assert args.recursive is bool(lyrics_parameters.RECURSIVE.default)
        assert args.provider == str(lyrics_parameters.PROVIDER.default)
        assert args.request_timeout == float(lyrics_parameters.TIMEOUT.default)
        assert args.skip_existing is bool(lyrics_parameters.SKIP_EXISTING.default)
        assert args.plain_fallback is bool(lyrics_parameters.PLAIN_FALLBACK.default)
        assert args.parallel_mode is bool(lyrics_parameters.PARALLEL.default)
        assert args.max_workers == int(lyrics_parameters.WORKERS.default)
        click_defaults = {param.name: param.default for param in lyrics_command.params}
        assert click_defaults["provider"] == str(lyrics_parameters.PROVIDER.default)
        assert click_defaults["request_timeout"] == float(
            lyrics_parameters.TIMEOUT.default
        )
        assert click_defaults["skip_existing"] is bool(
            lyrics_parameters.SKIP_EXISTING.default
        )
        assert click_defaults["plain_fallback"] is bool(
            lyrics_parameters.PLAIN_FALLBACK.default
        )
        assert click_defaults["parallel"] is bool(lyrics_parameters.PARALLEL.default)
        assert click_defaults["workers"] == int(lyrics_parameters.WORKERS.default)
        assert click_defaults["recursive"] is bool(lyrics_parameters.RECURSIVE.default)

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_lyrics_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_LYRICS)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_lyrics_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_LYRICS)


def _build_tempo_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Tempo Analyzer window under the shared test parent."""
    from tempo_analyzer.app import TempoAnalyzerApp

    monkeypatch.setattr(sys, "argv", ["tempo_analyzer"])
    top = tk.Toplevel(parent)
    top.withdraw()
    TempoAnalyzerApp(top)
    return top


def _build_tempo_card(parent: tk.Frame) -> None:
    """Build the Tempo Analyzer card with the state it reads."""
    from master_driver.ui.cards import tempo_card

    state = SimpleNamespace(
        module_toggles={"tempo": tk.BooleanVar(master=parent, value=True)},
        tempo_recursive=tk.BooleanVar(master=parent, value=False),
        tempo_scheme=tk.StringVar(master=parent, value="Italian"),
    )
    frame = tk.Frame(parent)
    frame.pack()
    tempo_card.build(frame, state)  # type: ignore[arg-type]


class TestTempoParity:
    """W3-9: the Tempo Analyzer window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from tempo_analyzer.core import parameters as tempo_parameters

        specs = tempo_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_TEMPO
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_TEMPO
        ]
        assert [spec.display_values() for spec in specs] == [
            control.choices for control in EXPECTED_TEMPO
        ]
        assert [spec.default for spec in specs] == [False, "Italian"]
        assert [spec.saved_key for spec in specs] == [
            "tempo_recursive",
            "tempo_scheme",
        ]
        assert tempo_parameters.EXTERNAL_CARD_SETTINGS == (
            "tempo_recursive",
            "tempo_scheme",
        )
        assert tempo_parameters.CARD_SETTING_ALIASES == {
            "tempo_recursive": "tempo_recursive",
            "tempo_scheme": "tempo_scheme",
        }

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from tempo_analyzer.cli import tempo as tempo_command
        from tempo_analyzer.core import parameters as tempo_parameters
        from tempo_analyzer.utils.cli_args import TempoAnalyzerArgs

        args = TempoAnalyzerArgs()
        assert args.recursive is bool(tempo_parameters.RECURSIVE.default)
        assert args.scheme is None
        click_defaults = {param.name: param.default for param in tempo_command.params}
        assert click_defaults["recursive"] is bool(tempo_parameters.RECURSIVE.default)
        assert click_defaults["scheme"] is None
        scheme_param = next(
            param for param in tempo_command.params if param.name == "scheme"
        )
        for choice in tempo_parameters.SCHEME.display_values():
            assert choice in (scheme_param.help or "")

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_tempo_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_TEMPO)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_tempo_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_TEMPO)


def _build_genre_sync_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Genre Sync window under the shared test parent."""
    from genre_sync.app import GenreSetterApp

    monkeypatch.setattr(sys, "argv", ["genre_sync"])
    top = tk.Toplevel(parent)
    top.withdraw()
    GenreSetterApp(top)
    return top


def _build_genre_sync_card(parent: tk.Frame) -> None:
    """Build the Genre Sync card with the state it reads."""
    from master_driver.ui.cards import genre_sync_card

    state = SimpleNamespace(
        module_toggles={"genre_sync": tk.BooleanVar(master=parent, value=True)},
        genre_sync_recursive=tk.BooleanVar(master=parent, value=False),
    )
    frame = tk.Frame(parent)
    frame.pack()
    genre_sync_card.build(frame, state)  # type: ignore[arg-type]


class TestGenreSyncParity:
    """W3-10: the Genre Sync window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from genre_sync.core import parameters as genre_parameters

        specs = genre_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_GENRE_SYNC
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_GENRE_SYNC
        ]
        assert [spec.display_values() for spec in specs] == [
            control.choices for control in EXPECTED_GENRE_SYNC
        ]
        assert [spec.default for spec in specs] == [False]
        assert [spec.saved_key for spec in specs] == ["genre_sync_recursive"]
        assert genre_parameters.EXTERNAL_CARD_SETTINGS == ("genre_sync_recursive",)
        assert genre_parameters.CARD_SETTING_ALIASES == {
            "genre_sync_recursive": "genre_sync_recursive"
        }

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from genre_sync.cli import genre_sync as genre_command
        from genre_sync.core import parameters as genre_parameters
        from genre_sync.utils.cli_args import GenreSyncArgs

        args = GenreSyncArgs()
        assert args.recursive is bool(genre_parameters.RECURSIVE.default)
        click_defaults = {param.name: param.default for param in genre_command.params}
        assert click_defaults["recursive"] is bool(genre_parameters.RECURSIVE.default)

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_genre_sync_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_GENRE_SYNC)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_genre_sync_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_GENRE_SYNC)


def _build_asx_window(parent: tk.Frame, monkeypatch: pytest.MonkeyPatch) -> tk.Toplevel:
    """Build the ASX Playlist Extractor window under the shared test parent."""
    from asx_extractor.app import ASXExtractorTool

    monkeypatch.setattr(sys, "argv", ["ASX_Playlist_Extractor.pyw"])
    top = tk.Toplevel(parent)
    top.withdraw()
    ASXExtractorTool(top)
    return top


def _build_asx_card(parent: tk.Frame) -> tk.Frame:
    """Build the ASX Playlist Extractor card with the state it reads."""
    from master_driver.ui.cards import asx_card

    state = SimpleNamespace(
        module_toggles={"asx_extractor": tk.BooleanVar(master=parent, value=True)},
        asx_extractor_toggle=tk.BooleanVar(master=parent, value=True),
        asx_recursive=tk.BooleanVar(master=parent, value=False),
    )
    frame = tk.Frame(parent)
    frame.pack()
    asx_card.build(frame, state)  # type: ignore[arg-type]
    return frame


class TestASXParity:
    """W4-14: the ASX Playlist Extractor window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from asx_extractor.core import parameters as asx_parameters

        specs = asx_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_ASX
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_ASX
        ]
        assert [spec.display_values() for spec in specs] == [
            control.choices for control in EXPECTED_ASX
        ]
        assert [spec.default for spec in specs] == [False]
        assert [spec.saved_key for spec in specs] == ["asx_recursive"]
        assert asx_parameters.EXTERNAL_CARD_SETTINGS == ("asx_recursive",)
        assert asx_parameters.CARD_SETTING_ALIASES == {"asx_recursive": "asx_recursive"}

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from asx_extractor.cli import asx_extract
        from asx_extractor.core import parameters as asx_parameters
        from asx_extractor.utils.cli_args import ASXExtractorArgs

        args = ASXExtractorArgs()
        assert args.recursive is bool(asx_parameters.RECURSIVE.default)
        assert args.recursive_given is False
        click_defaults = {param.name: param.default for param in asx_extract.params}
        assert click_defaults["recursive"] is bool(asx_parameters.RECURSIVE.default)

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_asx_window(parent, monkeypatch)
        try:
            shared = [control for control in _controls(top) if control.label]
            assert shared == list(EXPECTED_ASX)
            labels = _label_texts(top)
            assert "Also read sub-folders" not in labels
            assert any(
                isinstance(widget, tk.Checkbutton)
                and str(widget.cget("text")) == "Include subfolders"
                for widget in _all_descendants(top)
            )
            guide = next(
                widget
                for widget in _all_descendants(top)
                if getattr(widget, "target_key", "") == "asx_extractor.setup.recursive"
            )
            assert str(guide.cget("text")) == "Guide: Include Subfolders"
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        frame = _build_asx_card(parent)
        assert _controls(frame) == list(EXPECTED_ASX)
        labels = _label_texts(frame)
        assert "Also read sub-folders" not in labels
        guide = next(
            widget
            for widget in _all_descendants(frame)
            if getattr(widget, "target_key", "") == "asx_extractor.setup.recursive"
        )
        assert str(guide.cget("text")) == "Guide: Include Subfolders"


def _build_restoration_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Restoration window under the shared test parent."""
    from restoration.ui.app import RestorationApp

    monkeypatch.setattr(sys, "argv", ["restoration"])
    top = tk.Toplevel(parent)
    top.withdraw()
    RestorationApp(top)
    return top


def _build_restoration_card(parent: tk.Frame) -> None:
    """Build the Restoration card with the state it reads."""
    from master_driver.ui.cards import restoration_card

    state = SimpleNamespace(
        module_toggles={"restoration": tk.BooleanVar(master=parent, value=True)},
        restoration_recursive=tk.BooleanVar(master=parent, value=False),
        restore_mode=tk.StringVar(master=parent, value="declip"),
        restore_stages=tk.StringVar(master=parent, value=""),
        restore_threshold=tk.StringVar(master=parent, value="0.98"),
        restore_max_run=tk.StringVar(master=parent, value="50"),
        restore_crackle_ratio=tk.StringVar(master=parent, value="4"),
        restore_crackle_max_ms=tk.StringVar(master=parent, value="2"),
        restore_wow_drift=tk.StringVar(master=parent, value="3"),
        restore_dereverb_rt60=tk.StringVar(master=parent, value="0.6"),
    )
    frame = tk.Frame(parent)
    frame.pack()
    restoration_card.build(frame, state)  # type: ignore[arg-type]


class TestRestorationParity:
    """W4-1: the Restoration window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from restoration.core import parameters as restoration_parameters

        specs = restoration_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_RESTORATION
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_RESTORATION
        ]
        assert [spec.display_values() for spec in specs] == [
            control.choices for control in EXPECTED_RESTORATION
        ]
        assert [spec.default for spec in specs] == [
            control.default for control in EXPECTED_RESTORATION
        ]
        assert [spec.saved_key for spec in specs] == [
            "restoration_recursive",
            "restore_stages",
            "restore_mode",
            "restore_threshold",
            "restore_max_run",
            "restore_crackle_ratio",
            "restore_crackle_max_ms",
            "restore_wow_drift",
            "restore_dereverb_rt60",
        ]
        assert restoration_parameters.EXTERNAL_CARD_SETTINGS == tuple(
            spec.saved_key for spec in specs
        )
        assert restoration_parameters.CARD_SETTING_ALIASES == {
            spec.saved_key: spec.saved_key for spec in specs
        }

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from restoration.cli import declip as declip_command
        from restoration.core import parameters as restoration_parameters
        from restoration.utils.cli_args import RestorationArgs

        args = RestorationArgs()
        assert args.recursive is bool(restoration_parameters.RECURSIVE.default)
        assert args.mode == restoration_parameters.MODE.default
        assert args.threshold == restoration_parameters.THRESHOLD.default
        assert args.run_ms == restoration_parameters.MAX_RUN.default
        assert args.crackle_ratio == restoration_parameters.CRACKLE_RATIO.default
        assert args.crackle_max_ms == restoration_parameters.CRACKLE_MAX_MS.default
        assert args.wow_drift_cents == restoration_parameters.WOW_DRIFT.default
        assert args.dereverb_rt60 == restoration_parameters.DEREVERB_RT60.default
        assert args.stages == restoration_parameters.STAGES.default
        click_defaults = {param.name: param.default for param in declip_command.params}
        assert click_defaults["mode"] == restoration_parameters.MODE.default
        assert click_defaults["threshold"] == restoration_parameters.THRESHOLD.default
        assert click_defaults["max_run_ms"] == restoration_parameters.MAX_RUN.default
        assert (
            click_defaults["crackle_ratio"]
            == restoration_parameters.CRACKLE_RATIO.default
        )
        assert (
            click_defaults["crackle_max_ms"]
            == restoration_parameters.CRACKLE_MAX_MS.default
        )
        assert (
            click_defaults["wow_drift_cents"]
            == restoration_parameters.WOW_DRIFT.default
        )
        assert (
            click_defaults["dereverb_rt60"]
            == restoration_parameters.DEREVERB_RT60.default
        )
        assert click_defaults["recursive"] is bool(
            restoration_parameters.RECURSIVE.default
        )
        assert click_defaults["stages"] == restoration_parameters.STAGES.default
        mode_param = next(
            param for param in declip_command.params if param.name == "mode"
        )
        assert tuple(mode_param.type.choices) == (
            restoration_parameters.MODE.display_values()
        )

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_restoration_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_RESTORATION)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_restoration_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_RESTORATION)

    def test_the_card_states_that_diagnose_is_window_only(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        from restoration.core import parameters as restoration_parameters

        _build_restoration_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert restoration_parameters.DIAGNOSE_CARD_NOTE in _label_texts(card)


def _build_spectral_repair_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Spectral Repair window under the shared test parent."""
    from spectral_repair.app import SpectralRepairApp

    monkeypatch.setattr(sys, "argv", ["spectral_repair"])
    top = tk.Toplevel(parent)
    top.withdraw()
    SpectralRepairApp(top)
    return top


def _button_texts(root_widget: tk.Misc) -> list[str]:
    """Return every non-empty Button text under *root_widget*."""
    texts: list[str] = []
    for child in root_widget.winfo_children():
        if isinstance(child, tk.Button):
            text = str(child.cget("text"))
            if text:
                texts.append(text)
        texts.extend(_button_texts(child))
    return texts


def _build_spectral_repair_card(parent: tk.Frame) -> None:
    """Build the Spectral Repair card with the state it reads."""
    from master_driver.ui.cards import spectral_repair_card

    state = SimpleNamespace(
        module_toggles={"spectral_repair": tk.BooleanVar(master=parent, value=True)},
        spectral_repair_op=tk.StringVar(master=parent, value="attenuate"),
        spectral_repair_band=tk.StringVar(master=parent, value="50-60"),
        spectral_repair_db=tk.StringVar(master=parent, value="-12"),
        spectral_repair_start=tk.StringVar(master=parent, value="0"),
        spectral_repair_end=tk.StringVar(master=parent, value="0"),
        spectral_repair_method=tk.StringVar(master=parent, value="interpolate"),
        spectral_repair_n_fft=tk.StringVar(master=parent, value="2048"),
    )
    frame = tk.Frame(parent)
    frame.pack()
    spectral_repair_card.build(frame, state)  # type: ignore[arg-type]


class TestSpectralRepairParity:
    """W4-2: the Spectral Repair window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from spectral_repair.core import parameters as repair_parameters

        specs = repair_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_SPECTRAL_REPAIR
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_SPECTRAL_REPAIR
        ]
        assert [spec.display_values() for spec in specs] == [
            control.choices for control in EXPECTED_SPECTRAL_REPAIR
        ]
        assert [spec.default for spec in specs] == [
            control.default for control in EXPECTED_SPECTRAL_REPAIR
        ]
        assert [spec.saved_key for spec in specs] == [
            "spectral_repair_op",
            "spectral_repair_band",
            "spectral_repair_start",
            "spectral_repair_end",
            "spectral_repair_db",
            "spectral_repair_method",
            "spectral_repair_n_fft",
        ]
        assert repair_parameters.STATE_VARIABLES == {
            "operation": "spectral_repair_op",
            "band": "spectral_repair_band",
            "start_s": "spectral_repair_start",
            "end_s": "spectral_repair_end",
            "attenuation_db": "spectral_repair_db",
            "method": "spectral_repair_method",
            "n_fft": "spectral_repair_n_fft",
        }
        assert repair_parameters.EXTERNAL_CARD_SETTINGS == (
            "spectral_repair_op",
            "spectral_repair_band",
            "spectral_repair_start",
            "spectral_repair_end",
            "spectral_repair_db",
            "spectral_repair_method",
            "spectral_repair_n_fft",
        )
        assert repair_parameters.CARD_SETTING_ALIASES == {
            name: name for name in repair_parameters.EXTERNAL_CARD_SETTINGS
        }
        assert set(repair_parameters.SLIDER_NORMALIZERS) == {
            "attenuation_db",
            "n_fft",
        }
        assert repair_parameters.EDITOR_OPERATIONS == ("attenuate", "heal")
        assert repair_parameters.EDITOR_METHODS == (
            "interpolate",
            "spectral",
            "harmonic",
        )
        assert repair_parameters.TIME_RANGE_HINT == "0 = to end"
        assert "Regions" in repair_parameters.REGIONS_CARD_NOTE

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from spectral_repair.cli import spectral
        from spectral_repair.core import parameters as repair_parameters
        from spectral_repair.utils.cli_args import SpectralRepairArgs

        args = SpectralRepairArgs()
        assert args.operation == repair_parameters.OPERATION.default
        assert args.band_low_hz == repair_parameters.DEFAULT_BAND_LOW_HZ
        assert args.band_high_hz == repair_parameters.DEFAULT_BAND_HIGH_HZ
        assert args.attenuation_db == repair_parameters.ATTENUATION.default
        assert args.start_s == repair_parameters.DEFAULT_START_S
        assert args.end_s == repair_parameters.DEFAULT_END_S
        assert args.method == repair_parameters.METHOD.default
        assert args.n_fft == int(repair_parameters.N_FFT.default)
        click_defaults = {param.name: param.default for param in spectral.params}
        assert click_defaults["operation"] == repair_parameters.OPERATION.default
        assert click_defaults["band"] == repair_parameters.BAND.default
        assert click_defaults["attenuation_db"] == (
            repair_parameters.ATTENUATION.default
        )
        assert click_defaults["start_s"] == repair_parameters.DEFAULT_START_S
        assert click_defaults["end_s"] == repair_parameters.DEFAULT_END_S
        assert click_defaults["method"] == repair_parameters.METHOD.default
        assert click_defaults["n_fft"] == int(repair_parameters.N_FFT.default)
        op_param = next(param for param in spectral.params if param.name == "operation")
        method_param = next(
            param for param in spectral.params if param.name == "method"
        )
        assert tuple(op_param.type.choices) == repair_parameters.BATCH_OPERATIONS
        assert tuple(method_param.type.choices) == repair_parameters.EDITOR_METHODS

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from spectral_repair.core import parameters as repair_parameters

        top = _build_spectral_repair_window(parent, monkeypatch)
        try:
            controls = _controls(top)
            # The file picker has no row label; the Regions list is the
            # window-only interactive editor (W4-2).
            assert any(control.kind == "ordered_list" for control in controls)
            shared = [
                control
                for control in controls
                if control.label and control.kind != "ordered_list"
            ]
            assert shared == list(EXPECTED_SPECTRAL_REPAIR)
            labels = _label_texts(top)
            assert repair_parameters.TIME_RANGE_HINT in labels
            assert "Regions" in labels
            buttons = _button_texts(top)
            assert "Add Region" in buttons
            assert "Remove Region" in buttons
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_spectral_repair_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_SPECTRAL_REPAIR)
        assert "Regions" not in _label_texts(card)
        buttons = _button_texts(card)
        assert "Add Region" not in buttons
        assert "Remove Region" not in buttons

    def test_the_card_states_that_regions_are_window_only(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        from spectral_repair.core import parameters as repair_parameters

        _build_spectral_repair_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        texts = _label_texts(card)
        assert repair_parameters.REGIONS_CARD_NOTE in texts
        assert repair_parameters.TIME_RANGE_HINT in texts


def _build_tag_field_updater_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Tag Field Updater window under the shared test parent."""
    from tag_field_updater.ui.app import TagFieldUpdaterApp

    monkeypatch.setattr(sys, "argv", ["tag_field_updater"])
    top = tk.Toplevel(parent)
    top.withdraw()
    TagFieldUpdaterApp(top)
    return top


def _tag_field_updater_state(parent: tk.Frame) -> SimpleNamespace:
    """Return the card state variables Tag Field Updater reads."""
    return SimpleNamespace(
        module_toggles={"tag_field_updater": tk.BooleanVar(master=parent, value=True)},
        tag_field_updater_rule_template=tk.StringVar(master=parent, value=""),
        tag_field_updater_action_group=tk.StringVar(master=parent, value=""),
        tag_field_updater_filename_mode=tk.BooleanVar(master=parent, value=False),
        tag_field_updater_patterns=tk.StringVar(
            master=parent, value=TAG_FIELD_UPDATER_DEFAULT_PATTERNS
        ),
        tag_field_updater_only_fill_blanks=tk.BooleanVar(master=parent, value=True),
    )


def _build_tag_field_updater_card(parent: tk.Frame) -> None:
    """Build the Tag Field Updater card with the state it reads."""
    from master_driver.ui.cards import tag_field_updater_card

    state = _tag_field_updater_state(parent)
    frame = tk.Frame(parent)
    frame.pack()
    tag_field_updater_card.build(frame, state)  # type: ignore[arg-type]


def _all_button_texts(root_widget: tk.Misc) -> list[str]:
    """Return every non-empty button text on both Tk and ttk buttons."""
    from tkinter import ttk

    texts: list[str] = []
    for child in root_widget.winfo_children():
        if isinstance(child, (tk.Button, ttk.Button)):
            text = str(child.cget("text"))
            if text:
                texts.append(text)
        texts.extend(_all_button_texts(child))
    return texts


def _build_tag_editor_card(parent: tk.Frame) -> tk.Frame:
    """Build the Tag Editor card with the state it reads."""
    from master_driver.ui.cards import tag_editor_card

    state = SimpleNamespace(
        module_toggles={"tag_editor": tk.BooleanVar(master=parent, value=True)},
    )
    frame = tk.Frame(parent)
    frame.pack()
    tag_editor_card.build(frame, state)  # type: ignore[arg-type]
    return frame


class TestTagEditorParity:
    """W4-13: the Tag Editor card has no parameter rows and says so."""

    def test_the_shared_note_matches_the_presence_decision(self) -> None:
        from tag_editor.core import parameters as tag_parameters

        assert tag_parameters.NO_BATCH_SETTINGS_NOTE == (
            "Tag Editor has no batch settings and opens for interactive editing."
        )

    def test_the_card_has_no_parameter_rows_and_shows_the_note(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        from tag_editor.core import parameters as tag_parameters

        frame = _build_tag_editor_card(parent)
        assert _controls(frame) == []
        labels = _label_texts(frame)
        assert tag_parameters.NO_BATCH_SETTINGS_NOTE in labels
        guides = [
            widget
            for widget in _all_descendants(frame)
            if getattr(widget, "target_key", "") == "tag_editor.overview"
        ]
        assert len(guides) == 1

    def test_both_guides_repeat_the_card_note(self) -> None:
        from tag_editor.core import parameters as tag_parameters

        guides = (
            Path(__file__).resolve().parent.parent
            / "documentation"
            / "user_guides"
            / "individual_programs"
            / "tag_editor"
            / "Tag_Editor_User_Guide.md",
            Path(__file__).resolve().parent.parent
            / "documentation"
            / "user_guides"
            / "individual_programs"
            / "master_driver"
            / "Master_Driver_User_Guide.md",
        )
        for guide in guides:
            assert tag_parameters.NO_BATCH_SETTINGS_NOTE in guide.read_text(
                encoding="utf-8"
            )


class TestTagFieldUpdaterParity:
    """W4-3: the Tag Field Updater window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from tag_field_updater.core import parameters as tag_parameters

        specs = tag_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_TAG_FIELD_UPDATER
        ]
        assert [spec.kind for spec in specs] == [
            "text",
            "text",
            "switch",
            "multiline",
            "switch",
        ]
        assert [spec.default for spec in specs] == [
            control.default for control in EXPECTED_TAG_FIELD_UPDATER
        ]
        assert [spec.saved_key for spec in specs] == [
            "tag_field_updater_rule_template",
            "tag_field_updater_action_group",
            "tag_field_updater_filename_mode",
            "tag_field_updater_patterns",
            "tag_field_updater_only_fill_blanks",
        ]
        assert tag_parameters.PATTERNS.required_hint == (
            "Required when Tag from filenames is ticked \u2014 at least one "
            "filename pattern:"
        )
        assert tag_parameters.DRY_RUN_NOTE == (
            "Filename parses and rule templates start in Dry Run; choose Live "
            "Update to write."
        )

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from tag_field_updater.core import parameters as tag_parameters

        top = _build_tag_field_updater_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_TAG_FIELD_UPDATER)
            assert tag_parameters.DRY_RUN_NOTE in _label_texts(top)
            buttons = _all_button_texts(top)
            for name in ("Load", "Save as...", "Edit..."):
                assert name in buttons, name
            assert "interactive-only" not in "\n".join(_label_texts(top))
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        from tag_field_updater.core import parameters as tag_parameters

        _build_tag_field_updater_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_TAG_FIELD_UPDATER)
        assert tag_parameters.DRY_RUN_NOTE in _label_texts(card)
        buttons = _all_button_texts(card)
        for name in ("Load", "Save as...", "Edit..."):
            assert name in buttons, name
        assert "interactive-only" not in "\n".join(_label_texts(card))

    def test_the_required_hint_hides_and_shows_on_both_surfaces(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from master_driver.ui.cards import tag_field_updater_card
        from tag_field_updater.core import parameters as tag_parameters

        top = _build_tag_field_updater_window(parent, monkeypatch)
        try:
            filename_check = next(
                widget
                for widget in _all_descendants(top)
                if isinstance(widget, tk.Checkbutton)
                and str(widget.cget("text")) == "Tag from filenames"
            )
            mode_var = str(filename_check.cget("variable"))
            assert tag_parameters.REQUIRED_HINT not in _label_texts(top)
            top.setvar(mode_var, True)
            patterns_box = next(
                widget
                for widget in _all_descendants(top)
                if isinstance(widget, tk.Text)
            )
            patterns_box.delete("1.0", "end")
            patterns_box.edit_modified(True)
            patterns_box.event_generate("<<Modified>>")
            assert tag_parameters.REQUIRED_HINT in _label_texts(top)
            patterns_box.insert("1.0", "%artist% - %title%")
            patterns_box.edit_modified(True)
            patterns_box.event_generate("<<Modified>>")
            assert tag_parameters.REQUIRED_HINT not in _label_texts(top)
        finally:
            destroy_tk_tree(top)

        state = _tag_field_updater_state(parent)
        frame = tk.Frame(parent)
        frame.pack()
        tag_field_updater_card.build(frame, state)  # type: ignore[arg-type]
        card = frame.winfo_children()[0]
        state.tag_field_updater_patterns.set("")
        assert tag_parameters.REQUIRED_HINT not in _label_texts(card)
        state.tag_field_updater_filename_mode.set(True)
        assert tag_parameters.REQUIRED_HINT in _label_texts(card)
        state.tag_field_updater_patterns.set("%artist% - %title%")
        assert tag_parameters.REQUIRED_HINT not in _label_texts(card)


def _build_audio_joiner_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Audio Joiner window under the shared test parent."""
    from audio_joiner.app import AudioJoinerApp

    monkeypatch.setattr(sys, "argv", ["audio_joiner"])
    top = tk.Toplevel(parent)
    top.withdraw()
    AudioJoinerApp(top)
    return top


def _audio_joiner_state(parent: tk.Frame) -> SimpleNamespace:
    """Return the card state variables the Audio Joiner card reads."""
    return SimpleNamespace(
        module_toggles={"audio_joiner": tk.BooleanVar(master=parent, value=True)},
        dir_path=tk.StringVar(master=parent, value=""),
        audio_joiner_order=tk.StringVar(master=parent, value=""),
        audio_joiner_output=tk.StringVar(master=parent, value=""),
        audio_joiner_gap_ms=tk.StringVar(master=parent, value="0"),
        audio_joiner_crossfade_ms=tk.StringVar(master=parent, value="0"),
        audio_joiner_copy=tk.BooleanVar(master=parent, value=True),
    )


def _build_audio_joiner_card(parent: tk.Frame) -> None:
    """Build the Audio Joiner card with the state it reads."""
    from master_driver.ui.cards import audio_joiner_card

    state = _audio_joiner_state(parent)
    frame = tk.Frame(parent)
    frame.pack()
    audio_joiner_card.build(frame, state)  # type: ignore[arg-type]


class TestAudioJoinerParity:
    """W4-4: the Audio Joiner window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from audio_joiner.core import parameters as joiner_parameters

        specs = joiner_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_AUDIO_JOINER
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_AUDIO_JOINER
        ]
        assert [spec.default for spec in specs] == [
            control.default for control in EXPECTED_AUDIO_JOINER
        ]
        assert [spec.saved_key for spec in specs] == [
            "audio_joiner_order",
            "audio_joiner_output",
            "audio_joiner_gap_ms",
            "audio_joiner_crossfade_ms",
            "audio_joiner_copy",
        ]
        for spec, control in zip(
            (joiner_parameters.GAP, joiner_parameters.CROSSFADE),
            (EXPECTED_AUDIO_JOINER[2], EXPECTED_AUDIO_JOINER[3]),
            strict=True,
        ):
            assert (spec.minimum, spec.maximum) == control.bounds
            assert spec.step == control.step

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_audio_joiner_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_AUDIO_JOINER)
            buttons = _all_button_texts(top)
            for name in ("Move up", "Move down", "Reload"):
                assert name in buttons, name
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_audio_joiner_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_AUDIO_JOINER)
        buttons = _all_button_texts(card)
        for name in ("Move up", "Move down", "Reload"):
            assert name in buttons, name

    def test_both_browse_dialogs_use_the_shared_title_extension_and_filters(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from audio_joiner import app as joiner_app
        from audio_joiner.core import parameters as joiner_parameters
        from audio_joiner.ui import rows as joiner_rows
        from master_driver.ui.cards import audio_joiner_card

        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            joiner_rows.filedialog,
            "asksaveasfilename",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        stub = object.__new__(joiner_app.AudioJoinerApp)
        stub.output_path = SimpleNamespace(get=lambda: "", set=lambda _value: None)
        stub.folder_path = SimpleNamespace(get=lambda: "", set=lambda _value: None)
        joiner_app.AudioJoinerApp._browse_output(stub)
        window_kwargs = calls[-1]

        state = _audio_joiner_state(parent)
        frame = tk.Frame(parent)
        frame.pack()
        audio_joiner_card.build(frame, state)  # type: ignore[arg-type]
        browse = next(
            widget
            for widget in _all_descendants(frame)
            if isinstance(widget, tk.Button) and str(widget.cget("text")) == "Browse"
        )
        browse.invoke()
        card_kwargs = calls[-1]

        for kwargs in (window_kwargs, card_kwargs):
            assert kwargs["title"] == joiner_parameters.OUTPUT_DIALOG_TITLE
            assert (
                kwargs["defaultextension"] == joiner_parameters.OUTPUT_DIALOG_EXTENSION
            )
            assert kwargs["filetypes"] == list(
                joiner_parameters.OUTPUT_DIALOG_FILETYPES
            )
        assert window_kwargs == card_kwargs

    def test_the_card_edits_the_shared_segment_order(
        self,
        parent: tk.Frame,
        tmp_path: Any,
        isolated_preferences: Any,
    ) -> None:
        from audio_joiner.utils import config as joiner_config
        from master_driver.ui.cards import audio_joiner_card

        for name in ("a.wav", "b.wav"):
            (tmp_path / name).write_bytes(b"")
        state = _audio_joiner_state(parent)
        state.dir_path.set(str(tmp_path))
        frame = tk.Frame(parent)
        frame.pack()
        audio_joiner_card.build(frame, state)  # type: ignore[arg-type]
        listbox = next(
            widget
            for widget in _all_descendants(frame)
            if isinstance(widget, tk.Listbox)
        )
        buttons = {
            str(widget.cget("text")): widget
            for widget in _all_descendants(frame)
            if isinstance(widget, tk.Button)
        }

        assert [listbox.get(index) for index in range(listbox.size())] == [
            "a.wav",
            "b.wav",
        ]
        assert state.audio_joiner_order.get() == ""
        assert joiner_config.load_order() == ""

        listbox.selection_set(0)
        buttons["Move down"].invoke()

        assert state.audio_joiner_order.get() == "b.wav,a.wav"
        assert [listbox.get(index) for index in range(listbox.size())] == [
            "b.wav",
            "a.wav",
        ]
        assert listbox.curselection() == (1,)
        assert joiner_config.load_order() == "b.wav,a.wav"

        (tmp_path / "c.wav").write_bytes(b"")
        buttons["Reload"].invoke()

        assert [listbox.get(index) for index in range(listbox.size())] == [
            "b.wav",
            "a.wav",
            "c.wav",
        ]
        assert state.audio_joiner_order.get() == "b.wav,a.wav,c.wav"

    def test_a_folder_change_rescans_without_writing_the_order(
        self,
        parent: tk.Frame,
        tmp_path: Any,
        isolated_preferences: Any,
    ) -> None:
        from master_driver.ui.cards import audio_joiner_card

        first = tmp_path / "first"
        second = tmp_path / "second"
        first.mkdir()
        second.mkdir()
        for name in ("a.wav", "b.wav"):
            (first / name).write_bytes(b"")
        for name in ("c.wav", "d.wav"):
            (second / name).write_bytes(b"")
        state = _audio_joiner_state(parent)
        state.audio_joiner_order.set("b.wav")
        state.dir_path.set(str(first))
        frame = tk.Frame(parent)
        frame.pack()
        audio_joiner_card.build(frame, state)  # type: ignore[arg-type]
        listbox = next(
            widget
            for widget in _all_descendants(frame)
            if isinstance(widget, tk.Listbox)
        )

        assert [listbox.get(index) for index in range(listbox.size())] == [
            "b.wav",
            "a.wav",
        ]
        state.dir_path.set(str(second))

        assert [listbox.get(index) for index in range(listbox.size())] == [
            "c.wav",
            "d.wav",
        ]
        assert state.audio_joiner_order.get() == "b.wav"

    def test_destroying_the_card_editor_drops_its_variable_traces(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        from master_driver.ui.cards import audio_joiner_card

        state = _audio_joiner_state(parent)
        frame = tk.Frame(parent)
        frame.pack()
        audio_joiner_card.build(frame, state)  # type: ignore[arg-type]
        order_traces = len(state.audio_joiner_order.trace_info())
        dir_traces = len(state.dir_path.trace_info())
        assert order_traces >= 2
        assert dir_traces >= 1

        frame.destroy()
        parent.update()

        assert len(state.audio_joiner_order.trace_info()) == order_traces - 1
        assert len(state.dir_path.trace_info()) == dir_traces - 1


def _build_stem_separator_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Stem Separator window under the shared test parent."""
    from stem_separator.app import StemSeparatorApp

    monkeypatch.setattr(sys, "argv", ["Stem_Separator.pyw"])
    top = tk.Toplevel(parent)
    top.withdraw()
    StemSeparatorApp(top)
    return top


def _stem_separator_state(parent: tk.Frame) -> SimpleNamespace:
    """Return the card state variables the Stem Separator card reads."""
    return SimpleNamespace(
        module_toggles={"stem_separator": tk.BooleanVar(master=parent, value=True)},
        stem_recursive=tk.BooleanVar(master=parent, value=False),
        stem_separator_output_dir=tk.StringVar(master=parent, value=""),
        stem_separator_format=tk.StringVar(master=parent, value="wav"),
        stem_separator_bit_depth=tk.StringVar(master=parent, value="16"),
        stem_separator_sample_rate=tk.StringVar(master=parent, value="model"),
        stem_separator_model=tk.StringVar(master=parent, value="htdemucs"),
        stem_separator_device=tk.StringVar(master=parent, value="auto"),
        stem_separator_device_status=tk.StringVar(master=parent, value=""),
        stem_separator_two_stem=tk.BooleanVar(master=parent, value=False),
        stem_separator_vocals=tk.BooleanVar(master=parent, value=True),
        stem_separator_drums=tk.BooleanVar(master=parent, value=True),
        stem_separator_bass=tk.BooleanVar(master=parent, value=True),
        stem_separator_other=tk.BooleanVar(master=parent, value=True),
        stem_separator_guitar=tk.BooleanVar(master=parent, value=True),
        stem_separator_piano=tk.BooleanVar(master=parent, value=True),
        stem_separator_mix=tk.BooleanVar(master=parent, value=False),
    )


def _build_stem_separator_card(parent: tk.Frame) -> tk.Frame:
    """Build the Stem Separator card with the state it reads."""
    from master_driver.ui.cards import stem_separator_card

    state = _stem_separator_state(parent)
    frame = tk.Frame(parent)
    frame.pack()
    stem_separator_card.build(frame, state)  # type: ignore[arg-type]
    return frame


def _stem_grid_positions(widget: tk.Misc) -> dict[str, tuple[int, int]]:
    """Return each of the six stem checkboxes' grid cell."""
    labels = {stem.capitalize() for stem in SIX_STEM_NAMES}
    buttons = {
        str(child.cget("text")): child
        for child in _all_descendants(widget)
        if isinstance(child, tk.Checkbutton) and str(child.cget("text")) in labels
    }
    assert len(buttons) == len(SIX_STEM_NAMES)
    return {
        label: (
            int(button.grid_info()["row"]),
            int(button.grid_info()["column"]),
        )
        for label, button in buttons.items()
    }


_STEM_GRID_CELLS = {
    "Vocals": (0, 0),
    "Drums": (0, 1),
    "Bass": (0, 2),
    "Other": (1, 0),
    "Guitar": (1, 1),
    "Piano": (1, 2),
}


class TestStemSeparatorParity:
    """W4-5: the Stem Separator window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from stem_separator.core import parameters as stem_parameters

        specs = stem_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_STEM_SEPARATOR
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_STEM_SEPARATOR
        ]
        assert [spec.default for spec in specs] == [
            control.default for control in EXPECTED_STEM_SEPARATOR
        ]
        for spec, control in zip(specs, EXPECTED_STEM_SEPARATOR, strict=True):
            if control.choices:
                assert spec.display_values() == control.choices, spec.key
        assert [spec.saved_key for spec in specs] == [
            "stem_recursive",
            "stem_separator_output_dir",
            "stem_separator_format",
            "stem_separator_bit_depth",
            "stem_separator_sample_rate",
            "stem_separator_model",
            "stem_separator_device",
            "stem_separator_two_stem",
            "stem_separator_vocals",
            "stem_separator_drums",
            "stem_separator_bass",
            "stem_separator_other",
            "stem_separator_guitar",
            "stem_separator_piano",
            "stem_separator_mix",
        ]
        assert stem_parameters.REQUIRED_HINT == (
            "Required \u2014 each track gets its own subfolder here: "
            "vocals, drums, bass, other, guitar and piano. "
            "At least one stem must be ticked."
        )
        assert stem_parameters.OUTPUT_DIALOG_TITLE == "Select Stem Output Directory"

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from stem_separator.core import parameters as stem_parameters

        top = _build_stem_separator_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_STEM_SEPARATOR)
            assert stem_parameters.REQUIRED_HINT in _label_texts(top)
            titles = [
                str(widget.cget("text")).strip()
                for widget in _all_descendants(top)
                if isinstance(widget, tk.LabelFrame)
                and str(widget.cget("text")).strip() in stem_parameters.GROUP_TITLES
            ]
            assert titles == list(stem_parameters.GROUP_TITLES)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        from stem_separator.core import parameters as stem_parameters

        frame = _build_stem_separator_card(parent)
        assert _controls(frame) == list(EXPECTED_STEM_SEPARATOR)
        assert stem_parameters.REQUIRED_HINT in _label_texts(frame)
        titles = [
            text for text in _label_texts(frame) if text in stem_parameters.GROUP_TITLES
        ]
        assert titles == list(stem_parameters.GROUP_TITLES)

    def test_both_surfaces_use_the_same_three_column_stem_grid(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_stem_separator_window(parent, monkeypatch)
        try:
            assert _stem_grid_positions(top) == _STEM_GRID_CELLS
        finally:
            destroy_tk_tree(top)

        frame = _build_stem_separator_card(parent)
        assert _stem_grid_positions(frame) == _STEM_GRID_CELLS

    def test_the_required_hint_follows_the_six_stem_rule_on_both_surfaces(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from stem_separator.app import StemSeparatorApp
        from stem_separator.core import parameters as stem_parameters

        monkeypatch.setattr(sys, "argv", ["Stem_Separator.pyw"])
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = StemSeparatorApp(top)
            assert stem_parameters.REQUIRED_HINT in _label_texts(top)
            app.output_dir.set("D:/stems")
            assert stem_parameters.REQUIRED_HINT not in _label_texts(top)
            for var in app.stem_vars.values():
                var.set(False)
            assert stem_parameters.REQUIRED_HINT in _label_texts(top)
            app.model.set("htdemucs_6s")
            app.stem_vars["piano"].set(True)
            assert stem_parameters.REQUIRED_HINT not in _label_texts(top)
            app.model.set("htdemucs")
            assert stem_parameters.REQUIRED_HINT in _label_texts(top)
            app.two_stem.set(True)
            assert stem_parameters.REQUIRED_HINT not in _label_texts(top)
        finally:
            destroy_tk_tree(top)

        state = _stem_separator_state(parent)
        frame = tk.Frame(parent)
        frame.pack()
        from master_driver.ui.cards import stem_separator_card

        stem_separator_card.build(frame, state)  # type: ignore[arg-type]
        assert stem_parameters.REQUIRED_HINT in _label_texts(frame)
        state.stem_separator_output_dir.set("D:/stems")
        assert stem_parameters.REQUIRED_HINT not in _label_texts(frame)
        for stem in SIX_STEM_NAMES:
            getattr(state, f"stem_separator_{stem}").set(False)
        assert stem_parameters.REQUIRED_HINT in _label_texts(frame)
        state.stem_separator_model.set("htdemucs_6s")
        state.stem_separator_piano.set(True)
        assert stem_parameters.REQUIRED_HINT not in _label_texts(frame)
        state.stem_separator_model.set("htdemucs")
        assert stem_parameters.REQUIRED_HINT in _label_texts(frame)
        state.stem_separator_two_stem.set(True)
        assert stem_parameters.REQUIRED_HINT not in _label_texts(frame)

    def test_both_browse_dialogs_use_the_shared_title(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from master_driver.ui.cards import stem_separator_card
        from stem_separator.app import StemSeparatorApp
        from stem_separator.core import parameters as stem_parameters

        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            "audio_suite_shared.ui_helpers.browse_folder_dialog",
            lambda **kwargs: calls.append(kwargs),
        )
        stub = object.__new__(StemSeparatorApp)
        stub.output_dir = SimpleNamespace(get=lambda: "", set=lambda _v: None)
        StemSeparatorApp._browse_output(stub)
        window_kwargs = calls[-1]

        card_calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            "master_driver.ui.cards._card_base.filedialog.askdirectory",
            lambda **kwargs: card_calls.append(kwargs) or "",
        )
        frame = tk.Frame(parent)
        frame.pack()
        state = _stem_separator_state(parent)
        stem_separator_card.build(frame, state)  # type: ignore[arg-type]
        browse = next(
            widget
            for widget in _all_descendants(frame)
            if isinstance(widget, tk.Button) and str(widget.cget("text")) == "Browse"
        )
        browse.invoke()
        card_kwargs = card_calls[-1]

        for kwargs in (window_kwargs, card_kwargs):
            assert kwargs["title"] == stem_parameters.OUTPUT_DIALOG_TITLE


def _build_fingerprinter_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Audio Fingerprinter window under the shared test parent."""
    from audio_fingerprinter.app import FingerprinterApp

    monkeypatch.setattr(sys, "argv", ["audio_fingerprinter"])
    top = tk.Toplevel(parent)
    top.withdraw()
    FingerprinterApp(top)
    return top


def _build_fingerprinter_card(parent: tk.Frame) -> None:
    """Build the Audio Fingerprinter card with the state it reads."""
    from master_driver.ui.cards import fingerprinter_card

    toggle = tk.BooleanVar(master=parent, value=True)
    state = SimpleNamespace(
        module_toggles={"fingerprinter": toggle},
        fingerprinter_recursive=tk.BooleanVar(master=parent, value=False),
        fingerprinter_fpcalc=tk.StringVar(master=parent, value=""),
        fingerprinter_lookup=tk.BooleanVar(master=parent, value=True),
        fingerprinter_api_key=tk.StringVar(master=parent, value=""),
        fingerprinter_api_key_status=tk.StringVar(master=parent, value=""),
        fingerprinter_write_tags=tk.BooleanVar(master=parent, value=False),
        fingerprinter_write_mbids=tk.BooleanVar(master=parent, value=False),
        fingerprinter_mbid_region=tk.StringVar(master=parent, value=""),
        fingerprinter_musicbrainz=tk.BooleanVar(master=parent, value=False),
        fingerprinter_write_isrc=tk.BooleanVar(master=parent, value=False),
        fingerprinter_submit_isrc=tk.BooleanVar(master=parent, value=False),
        fingerprinter_mb_token=tk.StringVar(master=parent, value=""),
        fingerprinter_mb_token_status=tk.StringVar(master=parent, value=""),
        fingerprinter_album_mode=tk.BooleanVar(master=parent, value=False),
        fingerprinter_threshold=tk.StringVar(master=parent, value="0.5"),
        fingerprinter_max_length=tk.StringVar(master=parent, value="120"),
    )
    frame = tk.Frame(parent)
    frame.pack()
    fingerprinter_card.build(frame, state)  # type: ignore[arg-type]


class TestAudioFingerprinterParity:
    """W2-6: the Audio Fingerprinter window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from audio_fingerprinter.core import parameters as fp_parameters

        specs = fp_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_FINGERPRINTER
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_FINGERPRINTER
        ]
        assert [spec.saved_key for spec in specs] == [
            "fingerprinter_recursive",
            "fingerprinter_fpcalc",
            "fingerprinter_lookup",
            "acoustid_api_key",
            "fingerprinter_write_tags",
            "fingerprinter_write_mbids",
            "mbid_region",
            "fingerprinter_musicbrainz",
            "fingerprinter_write_isrc",
            "fingerprinter_submit_isrc",
            "musicbrainz_token",
            "fingerprinter_album_mode",
            "fingerprinter_threshold",
            "fingerprinter_max_length",
        ]
        assert fp_parameters.EXTERNAL_CARD_SETTINGS == (
            "fingerprinter_recursive",
            "fingerprinter_fpcalc",
            "fingerprinter_lookup",
            "fingerprinter_write_tags",
            "fingerprinter_write_mbids",
            "fingerprinter_mbid_region",
            "fingerprinter_musicbrainz",
            "fingerprinter_write_isrc",
            "fingerprinter_submit_isrc",
            "fingerprinter_album_mode",
            "fingerprinter_threshold",
            "fingerprinter_max_length",
        )
        assert fp_parameters.CARD_SETTING_ALIASES == {
            "fingerprinter_mbid_region": "mbid_region"
        }
        assert fp_parameters.FPCALC_DIALOG_TITLE == "Select fpcalc Executable"
        assert fp_parameters.FPCALC_FILETYPES == (
            ("Executable", "*.exe"),
            ("All files", "*.*"),
        )

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_fingerprinter_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_FINGERPRINTER)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_fingerprinter_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_FINGERPRINTER)

    def test_both_browse_dialogs_read_the_shared_title(
        self, parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_fingerprinter import app as fp_app
        from audio_fingerprinter.core import parameters as fp_parameters
        from master_driver.ui.cards import fingerprinter_card

        sentinel = "Sentinel fpcalc Executable"
        monkeypatch.setattr(fp_parameters, "FPCALC_DIALOG_TITLE", sentinel)
        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            fp_app.filedialog,
            "askopenfilename",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        stub = object.__new__(fp_app.FingerprinterApp)
        stub.fpcalc_path = SimpleNamespace(get=lambda: "", set=lambda _v: None)
        fp_app.FingerprinterApp._browse_fpcalc(stub)
        assert calls[-1]["title"] == sentinel

        calls.clear()
        monkeypatch.setattr(
            fingerprinter_card.filedialog,
            "askopenfilename",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        _build_fingerprinter_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        buttons: list[tk.Button] = []

        def collect(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                if isinstance(child, tk.Button):
                    buttons.append(child)
                collect(child)

        collect(card)
        browse = next(
            button for button in buttons if str(button.cget("text")) == "Browse"
        )
        browse.invoke()
        assert calls[-1]["title"] == sentinel


class TestChannelToolsParity:
    """The pilot window and card show the one canonical parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        specs = parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_CHANNEL_TOOLS
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_CHANNEL_TOOLS
        ]
        assert [spec.display_values() for spec in specs] == [
            control.choices for control in EXPECTED_CHANNEL_TOOLS
        ]
        assert [spec.saved_key for spec in specs] == [
            "channel_tools_recursive",
            "channel_tools_operation",
            "channel_tools_width",
            "channel_tools_source_channel",
            "channel_tools_invert",
        ]

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_CHANNEL_TOOLS)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_CHANNEL_TOOLS)


class TestTrackSplitterParity:
    """W2-1: the Track Splitter window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from track_splitter.core import parameters as track_parameters

        specs = track_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_TRACK_SPLITTER
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_TRACK_SPLITTER
        ]
        assert [spec.display_values() for spec in specs] == [
            control.choices for control in EXPECTED_TRACK_SPLITTER
        ]
        assert [spec.saved_key for spec in specs] == [
            "track_splitter_output_dir",
            "track_splitter_min_silence",
            "track_splitter_silence_db",
            "track_splitter_min_track",
            "track_splitter_boundary",
            "track_splitter_naming",
            "track_splitter_cue",
        ]

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_track_splitter_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_TRACK_SPLITTER)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_track_splitter_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_TRACK_SPLITTER)


def _build_file_reorganizer_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the File Reorganizer window into a Toplevel below *parent*."""
    from file_reorganizer.app import FileReorganizerApp

    monkeypatch.setattr(sys, "argv", ["file_reorganizer"])
    top = tk.Toplevel(parent)
    top.withdraw()
    FileReorganizerApp(top)
    return top


def _build_file_reorganizer_card(parent: tk.Frame) -> None:
    """Build the File Reorganizer card with the state it reads."""
    from master_driver.ui.cards import file_reorganizer_card

    toggle = tk.BooleanVar(master=parent, value=True)
    state = SimpleNamespace(
        module_toggles={"file_reorganizer": toggle},
        file_reorg_output_dir=tk.StringVar(master=parent, value=""),
        file_reorg_action=tk.StringVar(master=parent, value="copy"),
        file_reorg_specific_pattern=tk.StringVar(master=parent, value=DEFAULT_SPECIFIC),
        file_reorg_various_pattern=tk.StringVar(master=parent, value=DEFAULT_VARIOUS),
    )
    frame = tk.Frame(parent)
    frame.pack()
    file_reorganizer_card.build(frame, state)  # type: ignore[arg-type]


class TestFileReorganizerParity:
    """W2-2: the File Reorganizer window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from file_reorganizer.core import parameters as reorg_parameters

        specs = reorg_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_FILE_REORGANIZER
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_FILE_REORGANIZER
        ]
        assert [spec.display_values() for spec in specs] == [
            control.choices for control in EXPECTED_FILE_REORGANIZER
        ]
        assert [spec.saved_key for spec in specs] == [
            "file_reorganizer_dest_dir",
            "file_reorganizer_action",
            "file_reorganizer_specific_pattern",
            "file_reorganizer_various_pattern",
        ]

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_file_reorganizer_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_FILE_REORGANIZER)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_file_reorganizer_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_FILE_REORGANIZER)


def _build_cd_ripper_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Frame:
    """Build the CD Ripper output/format panel below *parent*."""
    from cd_ripper.ui.format_config_panel import FormatConfigPanel

    holder = tk.Frame(parent)
    holder.pack()
    panel = FormatConfigPanel(holder)
    panel.frame.pack(fill="both", expand=True)
    return holder


def _build_cd_ripper_card(parent: tk.Frame) -> None:
    """Build the CD Ripper card with the state it reads."""
    from master_driver.ui.cards import cd_ripper_card

    toggle = tk.BooleanVar(master=parent, value=True)
    state = SimpleNamespace(
        module_toggles={"cd_ripper": toggle},
        cd_ripper_toggle=toggle,
        cd_ripper_output_dir=tk.StringVar(master=parent, value=""),
        cd_ripper_format=tk.StringVar(master=parent, value="flac"),
        cd_ripper_quality=tk.StringVar(master=parent, value=""),
        cd_ripper_cue=tk.BooleanVar(master=parent, value=False),
        cd_ripper_verify=tk.StringVar(master=parent, value="twice"),
        cd_ripper_test_and_copy=tk.BooleanVar(master=parent, value=False),
        cd_ripper_read_mode=tk.StringVar(master=parent, value="secure"),
        cd_ripper_read_attempts=tk.StringVar(master=parent, value="4"),
        cd_ripper_tracks=tk.StringVar(master=parent, value=""),
    )
    frame = tk.Frame(parent)
    frame.pack()
    cd_ripper_card.build(frame, state)  # type: ignore[arg-type]


class TestCdRipperParity:
    """W2-3: the CD Ripper window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from cd_ripper.core import parameters as cd_parameters

        specs = cd_parameters.PARAMETERS
        # The quality slider is format-dependent, so it has no fixed choices
        # spec; the window and card tests below still compare its control.
        fixed = [control for control in EXPECTED_CD_RIPPER if control.kind != "slider"]
        assert [spec.label for spec in specs] == [control.label for control in fixed]
        assert [spec.kind for spec in specs] == [control.kind for control in fixed]
        assert [spec.display_values() for spec in specs] == [
            control.choices for control in fixed
        ]
        assert [spec.saved_key for spec in specs] == [
            "cd_ripper_output_dir",
            "cd_ripper_format",
            "cd_ripper_cue",
            "cd_ripper_verify",
            "cd_ripper_test_and_copy",
            "cd_ripper_read_mode",
            "cd_ripper_read_attempts",
        ]
        assert cd_parameters.QUALITY_LABEL == "Quality"
        assert cd_parameters.QUALITY_KEY == "cd_ripper_quality"
        assert cd_parameters.TRACKS.label == "Tracks:"

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        holder = _build_cd_ripper_window(parent, monkeypatch)
        try:
            assert _controls(holder) == list(EXPECTED_CD_RIPPER)
        finally:
            destroy_tk_tree(holder)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_cd_ripper_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_CD_RIPPER_CARD)


def _build_album_art_normalizer_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Album Art Normalizer window into a Toplevel below *parent*."""
    from album_art_normalizer.app import ArtNormalizerApp

    monkeypatch.setattr(sys, "argv", ["album_art_normalizer"])
    top = tk.Toplevel(parent)
    top.withdraw()
    ArtNormalizerApp(top)
    return top


def _build_album_art_normalizer_card(parent: tk.Frame) -> None:
    """Build the Album Art Normalizer card with the state it reads."""
    from master_driver.ui.cards import album_art_normalizer_card

    state = SimpleNamespace(
        module_toggles={
            "album_art_normalizer": tk.BooleanVar(master=parent, value=True)
        },
        art_normalizer_recursive=tk.BooleanVar(master=parent, value=False),
        art_normalizer_size=tk.StringVar(master=parent, value="800"),
    )
    frame = tk.Frame(parent)
    frame.pack()
    album_art_normalizer_card.build(frame, state)  # type: ignore[arg-type]


class TestAlbumArtNormalizerParity:
    """W2-4: the Album Art Normalizer window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from album_art_normalizer.core import parameters as art_parameters

        specs = art_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_ALBUM_ART_NORMALIZER
        ]
        assert [spec.kind for spec in specs] == ["switch", "choice_slider"]
        assert [spec.display_values() for spec in specs] == [
            (),
            ("600×600", "800×800", "1000×1000", "1200×1200"),
        ]
        assert [spec.saved_key for spec in specs] == [
            "art_normalizer_recursive",
            "art_normalizer_size",
        ]
        assert specs[1].stored_values() == ("600", "800", "1000", "1200")
        assert specs[1].default == "800"
        assert specs[1].default_display() == "800×800"
        assert art_parameters.RESOLUTION_RANGE_TEXT == "600 to 1200 px"

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_album_art_normalizer_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_ALBUM_ART_NORMALIZER)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_album_art_normalizer_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_ALBUM_ART_NORMALIZER)


def _build_music_format_converter_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Music Format Converter window into a Toplevel below *parent*."""
    from music_format_converter.app import MusicFormatConverterApp

    monkeypatch.setattr(sys, "argv", ["music_format_converter"])
    top = tk.Toplevel(parent)
    top.withdraw()
    MusicFormatConverterApp(top)
    return top


def _music_format_converter_state(parent: tk.Frame) -> SimpleNamespace:
    """Build the converter card state with the variables the card reads."""
    return SimpleNamespace(
        module_toggles={"converter": tk.BooleanVar(master=parent, value=True)},
        converter_toggle=tk.BooleanVar(master=parent, value=True),
        converter_output_dir=tk.StringVar(master=parent, value=""),
        converter_output_format=tk.StringVar(master=parent, value="mp3"),
        converter_overwrite=tk.StringVar(master=parent, value="replace"),
        converter_copy_stream=tk.BooleanVar(master=parent, value=False),
        converter_quality=tk.StringVar(master=parent, value="highest"),
        converter_rate_mode=tk.StringVar(master=parent, value="auto"),
        converter_bitrate_kbps=tk.StringVar(master=parent, value=""),
        converter_sample_rate=tk.StringVar(master=parent, value="source"),
        converter_resampler=tk.StringVar(master=parent, value="soxr"),
        converter_bit_depth=tk.StringVar(master=parent, value="auto"),
        converter_delete_originals=tk.BooleanVar(master=parent, value=False),
        converter_normalize_mp3=tk.BooleanVar(master=parent, value=False),
        converter_target_lufs=tk.StringVar(master=parent, value="-16.0"),
        converter_dither=tk.BooleanVar(master=parent, value=True),
    )


def _build_music_format_converter_card(parent: tk.Frame) -> None:
    """Build the Music Format Converter card with the state it reads."""
    from master_driver.ui.cards import converter_card

    state = _music_format_converter_state(parent)
    frame = tk.Frame(parent)
    frame.pack()
    converter_card.build(frame, state, on_browse_output=lambda: None)  # type: ignore[arg-type]


def _label_texts(root_widget: tk.Misc) -> list[str]:
    """Return every non-empty Label text under *root_widget*."""
    texts: list[str] = []
    for child in root_widget.winfo_children():
        if isinstance(child, tk.Label):
            text = str(child.cget("text"))
            if text:
                texts.append(text)
        texts.extend(_label_texts(child))
    return texts


class TestMusicFormatConverterParity:
    """W2-5: the converter window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from music_format_converter.core import parameters as converter_parameters

        specs = converter_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_MUSIC_FORMAT_CONVERTER
        ]
        assert [spec.kind for spec in specs] == [
            "folder",
            "choice",
            "choice",
            "switch",
            "choice",
            "choice",
            "text",
            "choice_slider",
            "choice",
            "choice_slider",
            "switch",
            "switch",
            "slider",
            "switch",
        ]
        for spec, control in zip(specs, EXPECTED_MUSIC_FORMAT_CONVERTER, strict=True):
            if control.choices:
                assert spec.display_values() == control.choices, spec.key
        assert converter_parameters.SAMPLE_RATE.display_values() == (
            "source",
            "44100",
            "48000",
            "88200",
            "96000",
            "176400",
            "192000",
        )
        assert converter_parameters.BIT_DEPTH.display_values() == (
            "auto",
            "16",
            "24",
            "32",
            "float",
        )
        assert [spec.saved_key for spec in specs] == [
            "converter_output_dir",
            "converter_output_format",
            "converter_overwrite",
            "converter_copy_stream",
            "converter_quality",
            "converter_rate_mode",
            "converter_bitrate_kbps",
            "converter_sample_rate",
            "converter_resampler",
            "converter_bit_depth",
            "converter_delete_originals",
            "converter_normalize_mp3",
            "converter_target_lufs",
            "converter_dither",
        ]
        assert converter_parameters.CARD_OVERWRITE.display_values() == (
            "replace",
            "skip",
            "rename",
        )
        assert converter_parameters.CARD_OVERWRITE.default == "replace"

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_music_format_converter_window(parent, monkeypatch)
        try:
            assert _controls(top) == list(EXPECTED_MUSIC_FORMAT_CONVERTER)
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        _build_music_format_converter_card(parent)
        card = parent.winfo_children()[0].winfo_children()[0]
        assert _controls(card) == list(EXPECTED_MUSIC_FORMAT_CONVERTER_CARD)

    def test_both_surfaces_show_the_same_bit_depth_reset_caption(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from master_driver.ui.cards import converter_card
        from music_format_converter.app import MusicFormatConverterApp
        from music_format_converter.core import parameters as converter_parameters

        expected = converter_parameters.bit_depth_reset_caption("24", "mp3")

        monkeypatch.setattr(sys, "argv", ["music_format_converter"])
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = MusicFormatConverterApp(top)
            app.output_format.set("wav")
            app.bit_depth.set("24")
            app.output_format.set("mp3")
            assert expected in _label_texts(top)
        finally:
            destroy_tk_tree(top)

        state = _music_format_converter_state(parent)
        frame = tk.Frame(parent)
        frame.pack()
        converter_card.build(frame, state, on_browse_output=lambda: None)  # type: ignore[arg-type]
        state.converter_output_format.set("wav")
        state.converter_bit_depth.set("24")
        state.converter_output_format.set("mp3")
        assert expected in _label_texts(frame)

    def test_both_browse_dialogs_read_the_shared_title(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_suite_shared import ui_helpers
        from master_driver.ui import utilities_window
        from music_format_converter import app as converter_app
        from music_format_converter.core import parameters as converter_parameters

        sentinel = "Sentinel Output Directory"
        monkeypatch.setattr(converter_parameters, "OUTPUT_DIR_DIALOG_TITLE", sentinel)
        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            ui_helpers.filedialog,
            "askdirectory",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        stub = object.__new__(converter_app.MusicFormatConverterApp)
        stub.output_folder = SimpleNamespace(get=lambda: "", set=lambda _v: None)
        converter_app.MusicFormatConverterApp._browse_output(stub)
        assert calls[-1]["title"] == sentinel

        calls.clear()
        monkeypatch.setattr(
            utilities_window.filedialog,
            "askdirectory",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        state = SimpleNamespace(
            converter_output_dir=SimpleNamespace(set=lambda _v: None)
        )
        utilities_window._browse_output(state)  # type: ignore[arg-type]
        assert calls[-1]["title"] == sentinel


def _build_waveform_editor_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Waveform Editor window under the shared test parent."""
    from waveform_editor.app import WaveformEditorApp

    monkeypatch.setattr(sys, "argv", ["Waveform_Editor.pyw"])
    top = tk.Toplevel(parent)
    top.withdraw()
    WaveformEditorApp(top)
    return top


def _waveform_editor_state(parent: tk.Frame) -> Any:
    """Return the card state variables the Waveform Editor card reads."""
    return SimpleNamespace(
        module_toggles={"waveform_editor": tk.BooleanVar(master=parent, value=True)},
        waveform_edits=tk.StringVar(master=parent, value=""),
        waveform_output_dir=tk.StringVar(master=parent, value=""),
        waveform_format=tk.StringVar(master=parent, value="auto"),
        waveform_in_place=tk.BooleanVar(master=parent, value=False),
    )


def _build_waveform_editor_card(parent: tk.Frame) -> tk.Frame:
    """Build the Waveform Editor card with the state it reads."""
    from master_driver.ui.cards import waveform_editor_card

    state = _waveform_editor_state(parent)
    frame = tk.Frame(parent)
    frame.pack()
    waveform_editor_card.build(frame, state)
    return frame


#: Controls the Waveform Editor window adds for interactive editing; they are
#: declared window-only on the card.
_WAVEFORM_WINDOW_ONLY_LABELS = frozenset(
    {
        "",
        "start",
        "Fade curve",
        "Gain (dB)",
        "Peak target (dBFS)",
        "Level match original and edited",
    }
)


class TestWaveformEditorParity:
    """W4-6: the Waveform Editor window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from waveform_editor.core import parameters as waveform_parameters

        specs = waveform_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_WAVEFORM_EDITOR
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_WAVEFORM_EDITOR
        ]
        assert [spec.default for spec in specs] == [
            control.default for control in EXPECTED_WAVEFORM_EDITOR
        ]
        assert specs[3].display_values() == ("auto", "wav", "flac")
        assert [spec.saved_key for spec in specs] == [
            "waveform_edits",
            "waveform_in_place",
            "waveform_output_dir",
            "waveform_format",
        ]
        assert waveform_parameters.STATE_VARIABLES == {
            "edits": "waveform_edits",
            "in_place": "waveform_in_place",
            "output_dir": "waveform_output_dir",
            "format": "waveform_format",
        }
        assert waveform_parameters.OUTPUT_DIALOG_TITLE == (
            "Select Waveform Output Folder"
        )
        assert "window" in waveform_parameters.INTERACTIVE_NOTE

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from waveform_editor.cli import waveform
        from waveform_editor.core import file_processor
        from waveform_editor.core import parameters as waveform_parameters
        from waveform_editor.utils.cli_args import WaveformEditorArgs

        args = WaveformEditorArgs()
        assert args.edits == waveform_parameters.EDIT_SCRIPT.default
        assert args.output_dir == waveform_parameters.OUTPUT_FOLDER.default
        assert args.format == waveform_parameters.OUTPUT_FORMAT.default
        assert args.in_place is waveform_parameters.IN_PLACE.default
        click_defaults = {param.name: param.default for param in waveform.params}
        assert click_defaults["output_dir"] is None
        assert click_defaults["output_format"] == (
            waveform_parameters.OUTPUT_FORMAT.default
        )
        assert click_defaults["in_place"] is waveform_parameters.IN_PLACE.default
        format_param = next(
            param for param in waveform.params if param.name == "output_format"
        )
        assert tuple(format_param.type.choices) == tuple(file_processor.FORMAT_CHOICES)

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from waveform_editor.core import parameters as waveform_parameters

        top = _build_waveform_editor_window(parent, monkeypatch)
        try:
            controls = _controls(top)
            labels = _label_texts(top)
            assert "Fade curve" in labels
            assert "Gain (dB)" in labels
            assert "Peak target (dBFS)" in labels
            assert any(
                control.label == "Level match original and edited"
                for control in controls
            )
            assert "Output" in labels
            assert waveform_parameters.EDIT_SCRIPT.label in labels
            shared = [
                control
                for control in controls
                if control.label not in _WAVEFORM_WINDOW_ONLY_LABELS
            ]
            assert shared == list(EXPECTED_WAVEFORM_EDITOR)
            buttons = _button_texts(top)
            assert "Apply script" in buttons
            assert "Browse" in buttons
            assert "Crop" in buttons
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        from waveform_editor.core import parameters as waveform_parameters

        frame = _build_waveform_editor_card(parent)
        assert _controls(frame) == list(EXPECTED_WAVEFORM_EDITOR)
        labels = _label_texts(frame)
        assert waveform_parameters.INTERACTIVE_NOTE in labels
        for window_only in (
            "Fade curve",
            "Gain (dB)",
            "Peak target (dBFS)",
            "Level match original and edited",
        ):
            assert window_only not in labels
        positions = [
            labels.index(control.label)
            for control in EXPECTED_WAVEFORM_EDITOR
            if control.label in labels
        ]
        assert positions == sorted(positions)

    def test_the_validation_caption_follows_the_shared_rule_on_both_surfaces(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from waveform_editor.app import WaveformEditorApp
        from waveform_editor.utils.cli_args import options_error

        monkeypatch.setattr(sys, "argv", ["Waveform_Editor.pyw"])
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = WaveformEditorApp(top)
            expected = options_error("nope:0-1", require_edits=False)
            assert expected not in _label_texts(top)
            app.script_var.set("nope:0-1")
            assert expected in _label_texts(top)
            app.script_var.set("gain:-3")
            assert expected not in _label_texts(top)
            app.output_format_var.set("mp3")
            assert "Format must be one of" in "\n".join(_label_texts(top))
        finally:
            destroy_tk_tree(top)

        state = _waveform_editor_state(parent)
        frame = tk.Frame(parent)
        frame.pack()
        from master_driver.ui.cards import waveform_editor_card

        waveform_editor_card.build(frame, state)
        assert "Give at least one edit" in "\n".join(_label_texts(frame))
        state.waveform_edits.set("gain:-3")
        assert "Give at least one edit" not in "\n".join(_label_texts(frame))
        state.waveform_in_place.set(True)
        state.waveform_output_dir.set("D:/out")
        assert "output folder" in "\n".join(_label_texts(frame))

    def test_both_browse_dialogs_use_the_shared_title(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from waveform_editor.app import WaveformEditorApp
        from waveform_editor.core import parameters as waveform_parameters
        from waveform_editor.ui import rows as waveform_rows

        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            waveform_rows.filedialog,
            "askdirectory",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        monkeypatch.setattr(sys, "argv", ["Waveform_Editor.pyw"])
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = WaveformEditorApp(top)
            app._browse_output()
            assert calls[-1]["title"] == waveform_parameters.OUTPUT_DIALOG_TITLE
        finally:
            destroy_tk_tree(top)

        calls.clear()
        frame = _build_waveform_editor_card(parent)
        browse = next(
            widget
            for widget in _all_descendants(frame)
            if isinstance(widget, tk.Button) and str(widget.cget("text")) == "Browse"
        )
        browse.invoke()
        assert calls[-1]["title"] == waveform_parameters.OUTPUT_DIALOG_TITLE

    def test_the_card_note_declares_the_interactive_controls_window_only(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        from waveform_editor.core import parameters as waveform_parameters

        frame = _build_waveform_editor_card(parent)
        note = waveform_parameters.INTERACTIVE_NOTE
        assert note in _label_texts(frame)
        for phrase in (
            "edit actions",
            "selection",
            "fade curve",
            "gain",
            "peak target",
            "playback",
            "Save actions",
            "window",
        ):
            assert phrase in note


def _build_spectral_viewer_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Spectral Viewer window under the shared test parent."""
    from spectral_viewer.app import SpectralViewerApp

    monkeypatch.setattr(sys, "argv", ["Spectral_Viewer.pyw"])
    top = tk.Toplevel(parent)
    top.withdraw()
    SpectralViewerApp(top)
    return top


def _spectral_viewer_state(parent: tk.Frame) -> Any:
    """Return the card state variables the Spectral Viewer card reads."""
    return SimpleNamespace(
        module_toggles={"spectral_viewer": tk.BooleanVar(master=parent, value=True)},
        spectral_output_dir=tk.StringVar(master=parent, value=""),
        spectral_start_s=tk.StringVar(master=parent, value="0"),
        spectral_end_s=tk.StringVar(master=parent, value="0"),
        spectral_max_freq=tk.StringVar(master=parent, value="0"),
        spectral_db_range=tk.StringVar(master=parent, value="80"),
        spectral_n_fft=tk.StringVar(master=parent, value="2048"),
        spectral_cmap=tk.StringVar(master=parent, value="magma"),
    )


def _build_spectral_viewer_card(parent: tk.Frame) -> tk.Frame:
    """Build the Spectral Viewer card with the state it reads."""
    from master_driver.ui.cards import spectral_viewer_card

    state = _spectral_viewer_state(parent)
    frame = tk.Frame(parent)
    frame.pack()
    spectral_viewer_card.build(frame, state)
    return frame


class TestSpectralViewerParity:
    """W4-7: the Spectral Viewer window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from spectral_viewer.core import parameters as viewer_parameters

        specs = viewer_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_SPECTRAL_VIEWER
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_SPECTRAL_VIEWER
        ]
        assert [spec.default for spec in specs] == [
            control.default for control in EXPECTED_SPECTRAL_VIEWER
        ]
        assert specs[4].minimum == 10.0 and specs[4].maximum == 140.0
        assert specs[4].step == 5.0
        assert specs[5].minimum == 256.0 and specs[5].maximum == 16384.0
        assert specs[5].step == 256.0
        assert specs[6].display_values() == (
            "magma",
            "inferno",
            "viridis",
            "plasma",
            "gray",
        )
        assert [spec.saved_key for spec in specs] == [
            "spectral_output_dir",
            "spectral_start_s",
            "spectral_end_s",
            "spectral_max_freq",
            "spectral_db_range",
            "spectral_n_fft",
            "spectral_cmap",
        ]
        assert viewer_parameters.STATE_VARIABLES == {
            "output_dir": "spectral_output_dir",
            "start_s": "spectral_start_s",
            "end_s": "spectral_end_s",
            "max_freq": "spectral_max_freq",
            "db_range": "spectral_db_range",
            "n_fft": "spectral_n_fft",
            "cmap": "spectral_cmap",
        }
        assert viewer_parameters.OUTPUT_DIALOG_TITLE == (
            "Select Spectrogram Export Folder"
        )

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from spectral_viewer.cli import spectrogram
        from spectral_viewer.core import parameters as viewer_parameters
        from spectral_viewer.utils.cli_args import SpectralViewerArgs

        args = SpectralViewerArgs()
        assert args.output_dir == viewer_parameters.OUTPUT_DIR.default
        assert args.n_fft == viewer_parameters.N_FFT.default
        assert args.db_range == viewer_parameters.DB_RANGE.default
        assert args.cmap == viewer_parameters.CMAP.default
        assert args.start_s == float(viewer_parameters.START_S.default)
        assert args.end_s == float(viewer_parameters.END_S.default)
        assert args.max_freq == float(viewer_parameters.MAX_FREQ.default)
        click_defaults = {param.name: param.default for param in spectrogram.params}
        assert click_defaults["output_dir"] is None
        assert click_defaults["n_fft"] == viewer_parameters.N_FFT.default
        assert click_defaults["db_range"] == viewer_parameters.DB_RANGE.default
        assert click_defaults["cmap"] == viewer_parameters.CMAP.default
        assert click_defaults["start"] == float(viewer_parameters.START_S.default)
        assert click_defaults["end"] == float(viewer_parameters.END_S.default)
        assert click_defaults["max_freq"] == float(viewer_parameters.MAX_FREQ.default)

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_spectral_viewer_window(parent, monkeypatch)
        try:
            shared = [control for control in _controls(top) if control.label]
            assert shared == list(EXPECTED_SPECTRAL_VIEWER)
            labels = _label_texts(top)
            for control in EXPECTED_SPECTRAL_VIEWER:
                assert control.label in labels
            buttons = _button_texts(top)
            for name in (
                "Browse",
                "Scan",
                "Render",
                "Export PNG",
                "Open in Waveform Editor",
            ):
                assert name in buttons
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        frame = _build_spectral_viewer_card(parent)
        assert _controls(frame) == list(EXPECTED_SPECTRAL_VIEWER)
        labels = _label_texts(frame)
        expected_labels = (
            "Export folder (optional):",
            "Time (s):",
            "Max frequency (Hz):",
            "Colour range (dB):",
            "FFT size (samples):",
            "Colour map:",
        )
        positions = [labels.index(label) for label in expected_labels]
        assert positions == sorted(positions)

    def test_the_validation_caption_follows_the_shared_rule_on_both_surfaces(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from spectral_viewer.app import SpectralViewerApp

        monkeypatch.setattr(sys, "argv", ["Spectral_Viewer.pyw"])
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = SpectralViewerApp(top)
            assert "Start must be 0 or greater." not in _label_texts(top)
            app.start_var.set("-1")
            labels = _label_texts(top)
            assert "Start must be 0 or greater." in labels
            caption_at = labels.index("Start must be 0 or greater.")
            assert labels.index("Max frequency (Hz):") < caption_at
            assert caption_at < labels.index("Colour range (dB):")
            app.start_var.set("0")
            app.end_var.set("5")
            app.start_var.set("5")
            labels = _label_texts(top)
            assert "End must be later than start." in labels
            caption_at = labels.index("End must be later than start.")
            assert labels.index("Max frequency (Hz):") < caption_at
            assert caption_at < labels.index("Colour range (dB):")
            app.start_var.set("0")
            app.end_var.set("0")
            assert "End must be later than start." not in _label_texts(top)
        finally:
            destroy_tk_tree(top)

        state = _spectral_viewer_state(parent)
        frame = tk.Frame(parent)
        frame.pack()
        from master_driver.ui.cards import spectral_viewer_card

        spectral_viewer_card.build(frame, state)
        assert "Start must be 0 or greater." not in _label_texts(frame)
        state.spectral_start_s.set("-1")
        labels = _label_texts(frame)
        assert "Start must be 0 or greater." in labels
        caption_at = labels.index("Start must be 0 or greater.")
        assert labels.index("Max frequency (Hz):") < caption_at
        assert caption_at < labels.index("Colour range (dB):")
        state.spectral_start_s.set("0")
        state.spectral_end_s.set("5")
        state.spectral_start_s.set("5")
        labels = _label_texts(frame)
        assert "End must be later than start." in labels
        caption_at = labels.index("End must be later than start.")
        assert labels.index("Max frequency (Hz):") < caption_at
        assert caption_at < labels.index("Colour range (dB):")

    def test_both_browse_dialogs_use_the_shared_title(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from spectral_viewer.app import SpectralViewerApp
        from spectral_viewer.core import parameters as viewer_parameters
        from spectral_viewer.ui import rows as viewer_rows

        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            viewer_rows.filedialog,
            "askdirectory",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        monkeypatch.setattr(sys, "argv", ["Spectral_Viewer.pyw"])
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = SpectralViewerApp(top)
            app._browse_export_folder()
            assert calls[-1]["title"] == viewer_parameters.OUTPUT_DIALOG_TITLE
        finally:
            destroy_tk_tree(top)

        calls.clear()
        frame = _build_spectral_viewer_card(parent)
        browse = next(
            widget
            for widget in _all_descendants(frame)
            if isinstance(widget, tk.Button) and str(widget.cget("text")) == "Browse"
        )
        browse.invoke()
        assert calls[-1]["title"] == viewer_parameters.OUTPUT_DIALOG_TITLE

    def test_a_launcher_merge_is_run_only_and_a_user_edit_saves(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        import json

        from spectral_viewer.app import SpectralViewerApp
        from spectral_viewer.tests.audio_fixtures import write_tone_wav
        from spectral_viewer.utils import cli_args
        from spectral_viewer.utils import config as prefs

        music = isolated_preferences.parent / "music"
        music.mkdir()
        write_tone_wav(music / "alpha.wav", seconds=1.0)
        prefs.save_output_dir("D:/saved-export")
        prefs.save_start_s("0.2")
        prefs.save_end_s("0.8")
        prefs.save_max_freq("4000")
        prefs.save_db_range("60")
        prefs.save_n_fft("1024")
        prefs.save_cmap("viridis")
        before = json.loads(isolated_preferences.read_text(encoding="utf-8"))
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "Spectral_Viewer.pyw",
                str(music),
                "--output-dir",
                "D:/run-export",
                "--cmap",
                "plasma",
            ],
        )
        parsed = cli_args.parse()
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = SpectralViewerApp(top, parsed=parsed)
            top.update_idletasks()
            top.update()
            assert app.path_var.get() == str(music)
            assert app.output_dir_var.get() == "D:/run-export"
            assert app.cmap_var.get() == "plasma"
            assert app.start_var.get() == "0.2"
            assert app.end_var.get() == "0.8"
            assert app.max_freq_var.get() == "4000"
            assert app.db_range_var.get() == "60"
            assert app.n_fft_var.get() == "1024"
            assert app._selected is not None
            assert app._selected.endswith("alpha.wav")
            after = json.loads(isolated_preferences.read_text(encoding="utf-8"))
            assert after == before

            app.cmap_var.set("inferno")
            app.output_dir_var.set("D:/user-export")
            app.db_range_var.set("70")
        finally:
            destroy_tk_tree(top)
        assert prefs.load_cmap() == "inferno"
        assert prefs.load_output_dir() == "D:/user-export"
        assert prefs.load_db_range() == "70"


def _build_duplicate_finder_window(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tk.Toplevel:
    """Build the Duplicate Finder window under the shared test parent."""
    from duplicate_finder.ui.app import DuplicateFinderApp

    monkeypatch.setattr(sys, "argv", ["Duplicate_Finder.pyw"])
    top = tk.Toplevel(parent)
    top.withdraw()
    DuplicateFinderApp(top)
    return top


def _duplicate_finder_state(parent: tk.Frame) -> Any:
    """Return the card state variables the Duplicate Finder card reads."""
    return SimpleNamespace(
        module_toggles={"duplicate_finder": tk.BooleanVar(master=parent, value=True)},
        duplicate_exact_mode=tk.StringVar(master=parent, value="off"),
        duplicate_threshold=tk.StringVar(master=parent, value="0.1"),
        duplicate_disposition=tk.StringVar(master=parent, value="quarantine"),
        duplicate_quarantine_dir=tk.StringVar(master=parent, value=""),
    )


def _build_duplicate_finder_card(parent: tk.Frame) -> tk.Frame:
    """Build the Duplicate Finder card with the state it reads."""
    from master_driver.ui.cards import duplicate_finder_card

    state = _duplicate_finder_state(parent)
    frame = tk.Frame(parent)
    frame.pack()
    duplicate_finder_card.build(frame, state)
    return frame


class TestDuplicateFinderParity:
    """W4-8: the Duplicate Finder window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from duplicate_finder.core import parameters as duplicate_parameters

        specs = duplicate_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_DUPLICATE_FINDER
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_DUPLICATE_FINDER
        ]
        assert [spec.default for spec in specs] == [
            control.default for control in EXPECTED_DUPLICATE_FINDER
        ]
        assert specs[0].display_values() == ("off", "only", "also")
        assert specs[1].minimum == 0.02 and specs[1].maximum == 0.4
        assert specs[1].step == 0.01
        assert specs[2].display_values() == (
            "quarantine",
            "delete",
            "asx-stub",
        )
        assert [spec.saved_key for spec in specs] == [
            "duplicate_exact_mode",
            "duplicate_threshold",
            "duplicate_disposition",
            "duplicate_quarantine_dir",
        ]
        assert duplicate_parameters.STATE_VARIABLES == {
            "exact_mode": "duplicate_exact_mode",
            "threshold": "duplicate_threshold",
            "disposition": "duplicate_disposition",
            "quarantine_dir": "duplicate_quarantine_dir",
        }
        assert duplicate_parameters.WINDOW_VARIABLES == {
            "exact_mode": "exact_mode",
            "threshold": "threshold",
            "disposition": "disposition",
            "quarantine_dir": "quarantine_dir",
        }
        assert duplicate_parameters.QUARANTINE_DIALOG_TITLE == (
            "Select Quarantine Folder"
        )

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from duplicate_finder.cli import duplicates
        from duplicate_finder.core import parameters as duplicate_parameters
        from duplicate_finder.utils.cli_args import DuplicateFinderArgs

        args = DuplicateFinderArgs()
        assert args.exact_mode == duplicate_parameters.EXACT_MODE.default
        assert args.threshold == float(duplicate_parameters.THRESHOLD.default)
        assert args.disposition == duplicate_parameters.DISPOSITION.default
        assert args.quarantine_dir == duplicate_parameters.QUARANTINE_DIR.default
        assert args.exact_mode_given is False
        assert args.threshold_given is False
        assert args.disposition_given is False
        assert args.quarantine_dir_given is False
        click_defaults = {param.name: param.default for param in duplicates.params}
        assert click_defaults["exact_mode"] == duplicate_parameters.EXACT_MODE.default
        assert click_defaults["threshold"] == float(
            duplicate_parameters.THRESHOLD.default
        )
        assert click_defaults["on_duplicate"] == (
            duplicate_parameters.DISPOSITION.default
        )
        assert click_defaults["quarantine_dir"] is None

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top = _build_duplicate_finder_window(parent, monkeypatch)
        try:
            shared = [control for control in _controls(top) if control.label]
            assert shared == list(EXPECTED_DUPLICATE_FINDER)
            labels = _label_texts(top)
            for control in EXPECTED_DUPLICATE_FINDER:
                assert control.label in labels
            assert DUPLICATE_FINDER_HINT in labels
            assert DUPLICATE_FINDER_QUARANTINE_HINT in labels
            assert "Browse" in _button_texts(top)
            quarantine_label = next(
                widget
                for widget in _all_descendants(top)
                if isinstance(widget, tk.Label)
                and str(widget.cget("text")) == "Quarantine folder:"
            )
            row_buttons = [
                str(child.cget("text"))
                for child in quarantine_label.master.winfo_children()
                if isinstance(child, tk.Button)
            ]
            assert row_buttons == ["Browse"]
            assert "Comparison" not in labels
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        frame = _build_duplicate_finder_card(parent)
        assert _controls(frame) == list(EXPECTED_DUPLICATE_FINDER)
        labels = _label_texts(frame)
        expected_labels = (
            "Exact matching:",
            "Similarity threshold:",
            "On duplicate:",
            "Quarantine folder:",
        )
        positions = [labels.index(label) for label in expected_labels]
        assert positions == sorted(positions)
        assert DUPLICATE_FINDER_HINT in labels
        assert DUPLICATE_FINDER_QUARANTINE_HINT in labels
        assert "Browse" in _button_texts(frame)
        assert "Comparison" not in labels

    def test_both_surfaces_show_the_shared_hints_and_grey_the_folder(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from duplicate_finder.ui.app import DuplicateFinderApp

        monkeypatch.setattr(sys, "argv", ["Duplicate_Finder.pyw"])
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = DuplicateFinderApp(top)
            assert DUPLICATE_FINDER_HINT in _label_texts(top)
            assert DUPLICATE_FINDER_QUARANTINE_HINT in _label_texts(top)
            frame = app._setup_frame
            assert str(frame._quarantine_entry.cget("state")) == "normal"
            assert str(frame._disposition_hint.cget("text")) == (DUPLICATE_FINDER_HINT)
            app.disposition.set("delete")
            assert str(frame._quarantine_entry.cget("state")) == "disabled"
            assert str(frame._quarantine_browse.cget("state")) == "disabled"
            assert str(frame._disposition_hint.cget("text")) == (
                DUPLICATE_FINDER_DELETE_HINT
            )
        finally:
            destroy_tk_tree(top)

        state = _duplicate_finder_state(parent)
        card = tk.Frame(parent)
        card.pack()
        from master_driver.ui.cards import duplicate_finder_card

        duplicate_finder_card.build(card, state)
        entry = next(
            widget
            for widget in _all_descendants(card)
            if isinstance(widget, tk.Entry)
            and str(widget.cget("textvariable")) == str(state.duplicate_quarantine_dir)
        )
        browse = next(
            widget
            for widget in _all_descendants(card)
            if isinstance(widget, tk.Button) and str(widget.cget("text")) == "Browse"
        )
        assert str(entry.cget("state")) == "normal"
        state.duplicate_disposition.set("delete")
        assert str(entry.cget("state")) == "disabled"
        assert str(browse.cget("state")) == "disabled"
        assert DUPLICATE_FINDER_DELETE_HINT in _label_texts(card)

    def test_both_browse_dialogs_use_the_shared_title(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from duplicate_finder.core import parameters as duplicate_parameters
        from duplicate_finder.ui import rows as duplicate_rows

        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            duplicate_rows.filedialog,
            "askdirectory",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        from duplicate_finder.ui.app import DuplicateFinderApp

        monkeypatch.setattr(sys, "argv", ["Duplicate_Finder.pyw"])
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = DuplicateFinderApp(top)
            app._browse_quarantine_folder()
            assert calls[-1]["title"] == duplicate_parameters.QUARANTINE_DIALOG_TITLE
        finally:
            destroy_tk_tree(top)

        calls.clear()
        frame = _build_duplicate_finder_card(parent)
        browse = next(
            widget
            for widget in _all_descendants(frame)
            if isinstance(widget, tk.Button) and str(widget.cget("text")) == "Browse"
        )
        browse.invoke()
        assert calls[-1]["title"] == duplicate_parameters.QUARANTINE_DIALOG_TITLE

    def test_a_launcher_merge_is_run_only_and_a_user_edit_saves(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        import json

        from duplicate_finder.ui.app import DuplicateFinderApp
        from duplicate_finder.utils import config as prefs

        music = isolated_preferences.parent / "music"
        music.mkdir()
        prefs.save_exact_mode("also")
        prefs.save_threshold("0.08")
        prefs.save_disposition("delete")
        prefs.save_quarantine_dir(str(isolated_preferences.parent / "saved-q"))
        before = json.loads(isolated_preferences.read_text(encoding="utf-8"))
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "Duplicate_Finder.pyw",
                str(music),
                "--dry",
                "--no-start",
                "--no-end",
                "--threshold",
                "0.25",
                "--quarantine-dir",
                "",
                "--exact",
                "only",
            ],
        )
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = DuplicateFinderApp(top)
            top.update_idletasks()
            top.update()
            assert app.folder_path.get() == str(music)
            assert app.exact_mode.get() == "only"
            assert float(app.threshold.get()) == pytest.approx(0.25)
            assert app.quarantine_dir.get() == ""
            assert app.disposition.get() == "delete"
            after = json.loads(isolated_preferences.read_text(encoding="utf-8"))
            after.pop("duplicate_finder_window", None)
            assert after == before

            app.exact_mode.set("off")
            app.threshold.set(0.3)
            app.disposition.set("quarantine")
            app.quarantine_dir.set("D:/user-q")
        finally:
            destroy_tk_tree(top)
        assert prefs.load_exact_mode() == "off"
        assert prefs.load_threshold() == "0.3"
        assert prefs.load_disposition() == "quarantine"
        assert prefs.load_quarantine_dir() == "D:/user-q"


def _library_stats_state(parent: tk.Frame) -> Any:
    """Return the card state variables the Library Statistics card reads."""
    return SimpleNamespace(
        module_toggles={"library_stats": tk.BooleanVar(master=parent, value=True)},
        library_stats_toggle=tk.BooleanVar(master=parent, value=True),
        library_stats_incremental=tk.StringVar(
            master=parent, value=library_stats_parameters.SCAN_MODE.default
        ),
        library_stats_camelot=tk.BooleanVar(master=parent, value=False),
        library_stats_export_csv=tk.StringVar(master=parent, value=""),
        library_stats_export_json=tk.StringVar(master=parent, value=""),
        library_stats_export_m3u=tk.StringVar(master=parent, value=""),
        library_stats_export_html=tk.StringVar(master=parent, value=""),
        library_stats_export_rekordbox=tk.StringVar(master=parent, value=""),
    )


def _build_library_stats_card(parent: tk.Frame) -> tk.Frame:
    """Build the Library Statistics card with the state it reads."""
    from master_driver.ui.cards import library_stats_card

    state = _library_stats_state(parent)
    frame = tk.Frame(parent)
    frame.pack()
    library_stats_card.build(frame, state)
    return frame


def _build_library_stats_window(
    parent: tk.Frame,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Any,
) -> tuple[tk.Toplevel, Any, Any]:
    """Build the Library Statistics window with an isolated cache."""
    from library_stats import app as library_app
    from library_stats.library_cache import LibraryCache

    cache = LibraryCache(str(tmp_path / "library_cache.db"))
    monkeypatch.setattr(library_app, "LibraryCache", lambda *args, **kwargs: cache)
    monkeypatch.setattr(sys, "argv", ["Library_Stats.pyw"])
    top = tk.Toplevel(parent)
    top.withdraw()
    app = library_app.LibraryStatsApp(top)
    return top, app, cache


def _library_stats_export_button(surface: tk.Misc, key: str) -> tk.Button:
    """Return the Browse button for one export row."""
    caption_text = next(
        spec.label for spec in library_stats_parameters.PARAMETERS if spec.key == key
    )
    caption = next(
        widget
        for widget in _all_descendants(surface)
        if isinstance(widget, tk.Label) and str(widget.cget("text")) == caption_text
    )
    return next(
        child
        for child in caption.master.winfo_children()
        if isinstance(child, tk.Button) and str(child.cget("text")) == "Browse"
    )


def _build_artwork_card(parent: tk.Frame) -> tk.Frame:
    """Build the Artwork Extractor card with the state it reads."""
    from master_driver.ui.cards import artwork_card

    state = SimpleNamespace(
        module_toggles={"artwork": tk.BooleanVar(master=parent, value=True)},
        artwork_recursive=tk.BooleanVar(master=parent, value=False),
        artwork_sidecar_name=tk.StringVar(master=parent, value="cover"),
        artwork_force=tk.BooleanVar(master=parent, value=False),
    )
    frame = tk.Frame(parent)
    frame.pack()
    artwork_card.build(frame, state)  # type: ignore[arg-type]
    return frame


def _build_artwork_window(
    parent: tk.Frame,
    monkeypatch: pytest.MonkeyPatch,
    parsed: Any = None,
) -> tuple[tk.Toplevel, Any]:
    """Build the real Artwork Extractor window into a Toplevel below *parent*."""
    from artwork_extractor.app import ArtworkExtractorApp

    monkeypatch.setattr(sys, "argv", ["Artwork_Extractor.pyw"])
    top = tk.Toplevel(parent)
    top.withdraw()
    app = ArtworkExtractorApp(top, parsed=parsed)
    return top, app


class TestArtworkParity:
    """W4-10: the Artwork Extractor window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from artwork_extractor.core import parameters as artwork_parameters

        specs = artwork_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_ARTWORK
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_ARTWORK
        ]
        assert [spec.default for spec in specs] == [
            control.default for control in EXPECTED_ARTWORK
        ]
        assert [spec.saved_key for spec in specs] == [
            "artwork_recursive",
            "artwork_sidecar_name",
            "artwork_force",
        ]
        assert artwork_parameters.STATE_VARIABLES == {
            "recursive": "artwork_recursive",
            "sidecar_name": "artwork_sidecar_name",
            "force": "artwork_force",
        }
        assert artwork_parameters.WINDOW_VARIABLES == {
            "recursive": "recursive_var",
            "sidecar_name": "sidecar_name",
            "force": "force_var",
        }

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from artwork_extractor import cli as artwork_cli
        from artwork_extractor.core import parameters as artwork_parameters
        from artwork_extractor.utils.cli_args import ArtworkArgs

        args = ArtworkArgs()
        assert args.recursive is artwork_parameters.RECURSIVE.default
        assert args.sidecar_name == artwork_parameters.SIDECAR_NAME.default
        assert args.force is artwork_parameters.FORCE.default
        for spec in artwork_parameters.PARAMETERS:
            assert getattr(args, f"{spec.key}_given") is False
        assert args.run_mode_given is False
        extract = artwork_cli.artwork_group.commands["extract"]
        extract_params = {param.name: param for param in extract.params}
        assert extract_params["name"].default == artwork_parameters.SIDECAR_NAME.default
        assert extract_params["force"].default is bool(artwork_parameters.FORCE.default)
        assert extract_params["recursive"].default is bool(
            artwork_parameters.RECURSIVE.default
        )
        report = artwork_cli.artwork_group.commands["report"]
        report_params = {param.name: param for param in report.params}
        assert report_params["recursive"].default is bool(
            artwork_parameters.RECURSIVE.default
        )

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top, app = _build_artwork_window(parent, monkeypatch)
        try:
            shared = [control for control in _controls(top) if control.label]
            assert shared == list(EXPECTED_ARTWORK)
            labels = _label_texts(top)
            assert "Also read sub-folders" not in labels
            assert any(
                isinstance(widget, tk.Checkbutton)
                and str(widget.cget("text")) == "Include subfolders"
                for widget in _all_descendants(top)
            )
            assert "Sidecar name:" in labels
            assert app.controls_panel is not None
            caption = next(
                widget
                for widget in _all_descendants(top)
                if isinstance(widget, tk.Label)
                and str(widget.cget("text")) == "Sidecar name:"
            )
            assert int(caption.cget("width")) == 22
            guide = next(
                widget
                for widget in _all_descendants(top)
                if isinstance(widget, tk.Button)
                and str(widget.cget("text")) == "Guide: Sidecar name"
            )
            assert getattr(guide, "target_key", "") == (
                "artwork_extractor.setup.sidecar"
            )
            assert guide.master is caption.master
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        frame = _build_artwork_card(parent)
        assert _controls(frame) == list(EXPECTED_ARTWORK)
        labels = _label_texts(frame)
        assert "Also read sub-folders" not in labels
        assert "Sidecar name:" in labels
        captions = [
            widget
            for widget in _all_descendants(frame)
            if isinstance(widget, tk.Label)
            and str(widget.cget("text")) == "Sidecar name:"
        ]
        assert len(captions) == 1
        assert int(captions[0].cget("width")) == 22

    def test_the_card_blocks_an_invalid_sidecar_name(self, parent: tk.Frame) -> None:
        from master_driver.runner import arg_builder

        state = SimpleNamespace(
            artwork_sidecar_name=tk.StringVar(master=parent, value="../escape"),
            artwork_force=tk.BooleanVar(master=parent, value=False),
            artwork_recursive=tk.BooleanVar(master=parent, value=False),
        )
        args = arg_builder._build_artwork_args(
            state, "C:/music", "--dry", "--no-start", "--no-end"
        )
        assert args == []
        assert "bare file name" in getattr(args, "reason", "")

    def test_launcher_overrides_are_run_only_and_a_user_edit_saves(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
        tmp_path: Any,
    ) -> None:
        import json

        from artwork_extractor.app import ArtworkExtractorApp
        from artwork_extractor.utils import cli_args
        from artwork_extractor.utils import config as prefs

        music = tmp_path / "music"
        music.mkdir()
        prefs.save_recursive(False)
        prefs.save_sidecar_name("saved")
        prefs.save_force(True)
        before = json.loads(isolated_preferences.read_text(encoding="utf-8"))
        before.pop("last_directory", None)
        before.pop("artwork_extractor_window", None)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "Artwork_Extractor.pyw",
                str(music),
                "--dry",
                "--name",
                "run",
                "--no-force",
                "--recursive",
            ],
        )
        parsed = cli_args.parse()
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = ArtworkExtractorApp(top, parsed=parsed)
            top.update_idletasks()
            top.update()
            assert app.folder_path.get() == str(music)
            assert app.run_mode.get() == "Dry Run"
            assert app.sidecar_name.get() == "run"
            assert app.force_var.get() is False
            assert app.recursive_var.get() is True
            after = json.loads(isolated_preferences.read_text(encoding="utf-8"))
            after.pop("last_directory", None)
            after.pop("artwork_extractor_window", None)
            assert after == before

            app.sidecar_name.set("user")
            app.force_var.set(True)
            app.recursive_var.set(False)
        finally:
            destroy_tk_tree(top)
        assert prefs.load_sidecar_name() == "user"
        assert prefs.load_force() is True
        assert prefs.load_recursive() is False


def _build_cue_sheet_card(parent: tk.Frame) -> tk.Frame:
    """Build the CUE Sheet Generator card with the state it reads."""
    from master_driver.ui.cards import cue_sheet_card

    state = SimpleNamespace(
        module_toggles={"cue_sheet": tk.BooleanVar(master=parent, value=True)},
        cue_sheet_output=tk.StringVar(master=parent, value=""),
        cue_sheet_album_title=tk.StringVar(master=parent, value=""),
        cue_sheet_album_artist=tk.StringVar(master=parent, value=""),
    )
    frame = tk.Frame(parent)
    frame.pack()
    cue_sheet_card.build(frame, state)  # type: ignore[arg-type]
    return frame


def _build_cue_sheet_window(
    parent: tk.Frame,
    monkeypatch: pytest.MonkeyPatch,
    parsed: Any = None,
) -> tuple[tk.Toplevel, Any]:
    """Build the real CUE Sheet Generator window into a Toplevel below *parent*."""
    from cue_sheet.app import CueSheetApp

    monkeypatch.setattr(sys, "argv", ["Cue_Sheet_Generator.pyw"])
    top = tk.Toplevel(parent)
    top.withdraw()
    app = CueSheetApp(top, parsed=parsed)
    return top, app


def _cue_sheet_browse_button(surface: tk.Misc) -> tk.Button:
    """Return the Browse button for the canonical Sheet file row."""
    caption = next(
        widget
        for widget in _all_descendants(surface)
        if isinstance(widget, tk.Label)
        and str(widget.cget("text")) == "Sheet file (optional):"
    )
    return next(
        child
        for child in caption.master.winfo_children()
        if isinstance(child, tk.Button) and str(child.cget("text")) == "Browse"
    )


class TestCueSheetParity:
    """W4-11: the CUE Sheet Generator window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from cue_sheet.core import parameters as cue_parameters

        specs = cue_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_CUE_SHEET
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_CUE_SHEET
        ]
        assert [spec.default for spec in specs] == [
            control.default for control in EXPECTED_CUE_SHEET
        ]
        assert [spec.saved_key for spec in specs] == [
            "cue_sheet_output",
            "cue_sheet_album_title",
            "cue_sheet_album_artist",
        ]
        assert cue_parameters.STATE_VARIABLES == {
            "sheet_file": "cue_sheet_output",
            "album_title": "cue_sheet_album_title",
            "album_artist": "cue_sheet_album_artist",
        }
        assert cue_parameters.WINDOW_VARIABLES == {
            "sheet_file": "output_path",
            "album_title": "album_title",
            "album_artist": "album_artist",
        }
        assert cue_parameters.EXTERNAL_CARD_SETTINGS == (
            "cue_sheet_output",
            "cue_sheet_album_title",
            "cue_sheet_album_artist",
        )
        assert cue_parameters.CARD_SETTING_ALIASES == {
            "cue_sheet_output": "cue_sheet_output",
            "cue_sheet_album_title": "cue_sheet_album_title",
            "cue_sheet_album_artist": "cue_sheet_album_artist",
        }
        assert cue_parameters.DEFAULT_SHEET_NAME == "album.cue"
        dialog = cue_parameters.SHEET_FILE_DIALOG
        assert (dialog.title, dialog.extension) == ("Select CUE Sheet File", ".cue")
        assert tuple(dialog.filetypes) == (
            ("CUE sheet", "*.cue"),
            ("All files", "*.*"),
        )

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from cue_sheet import cli as cue_cli
        from cue_sheet.core import parameters as cue_parameters
        from cue_sheet.utils.cli_args import CueSheetArgs

        args = CueSheetArgs()
        assert args.output == cue_parameters.SHEET_FILE.default == ""
        assert args.album_title == cue_parameters.ALBUM_TITLE.default == ""
        assert args.album_artist == cue_parameters.ALBUM_ARTIST.default == ""
        for spec in cue_parameters.PARAMETERS:
            assert getattr(args, f"{spec.key}_given") is False
        assert args.run_mode_given is False
        generate = cue_cli.cue_group.commands["generate"]
        generate_params = {param.name: param for param in generate.params}
        assert generate_params["output"].default is None
        assert generate_params["title"].default is None
        assert generate_params["artist"].default is None

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top, app = _build_cue_sheet_window(parent, monkeypatch)
        try:
            shared = [control for control in _controls(top) if control.label]
            assert shared == list(EXPECTED_CUE_SHEET)
            labels = _label_texts(top)
            assert "Sheet file:" not in labels
            assert "Sheet file (optional):" in labels
            assert "Album title:" in labels
            assert "Album artist:" in labels
            for text in (
                "Sheet file (optional):",
                "Album title:",
                "Album artist:",
            ):
                caption = next(
                    widget
                    for widget in _all_descendants(top)
                    if isinstance(widget, tk.Label) and str(widget.cget("text")) == text
                )
                assert int(caption.cget("width")) == 22
            assert app.controls_panel is not None
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        frame = _build_cue_sheet_card(parent)
        assert _controls(frame) == list(EXPECTED_CUE_SHEET)
        labels = _label_texts(frame)
        assert "Sheet file:" not in labels
        assert "Sheet file (optional):" in labels
        for text in (
            "Sheet file (optional):",
            "Album title:",
            "Album artist:",
        ):
            captions = [
                widget
                for widget in _all_descendants(frame)
                if isinstance(widget, tk.Label) and str(widget.cget("text")) == text
            ]
            assert len(captions) == 1
            assert int(captions[0].cget("width")) == 22

    def test_both_surfaces_use_the_shared_sheet_file_dialog(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
        tmp_path: Any,
    ) -> None:
        from cue_sheet.core import parameters as cue_parameters
        from cue_sheet.ui import rows as cue_rows

        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            cue_rows.filedialog,
            "asksaveasfilename",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        music = tmp_path / "music"
        music.mkdir()
        top, app = _build_cue_sheet_window(parent, monkeypatch)
        try:
            app.folder_path.set(str(music))
            app.output_path.set("")
            _cue_sheet_browse_button(top).invoke()
        finally:
            destroy_tk_tree(top)
        dialog = cue_parameters.SHEET_FILE_DIALOG
        assert calls[-1]["title"] == dialog.title
        assert calls[-1]["defaultextension"] == dialog.extension
        assert tuple(calls[-1]["filetypes"]) == tuple(dialog.filetypes)
        assert calls[-1]["initialfile"] == cue_parameters.DEFAULT_SHEET_NAME
        assert calls[-1]["initialdir"] == str(music)

        calls.clear()
        frame = _build_cue_sheet_card(parent)
        _cue_sheet_browse_button(frame).invoke()
        assert calls[-1]["title"] == dialog.title
        assert calls[-1]["defaultextension"] == dialog.extension
        assert tuple(calls[-1]["filetypes"]) == tuple(dialog.filetypes)
        assert calls[-1]["initialfile"] == cue_parameters.DEFAULT_SHEET_NAME

    def test_a_silent_launch_keeps_saved_values_and_live_mode(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from cue_sheet.utils import config as prefs

        prefs.save_sheet_file("D:/saved/album.cue")
        prefs.save_album_title("Saved Album")
        prefs.save_album_artist("Saved Artist")
        top, app = _build_cue_sheet_window(parent, monkeypatch)
        try:
            assert app.output_path.get() == "D:/saved/album.cue"
            assert app.album_title.get() == "Saved Album"
            assert app.album_artist.get() == "Saved Artist"
            assert app.run_mode.get() == "Live Update"
        finally:
            destroy_tk_tree(top)

    def test_launcher_overrides_are_run_only_and_a_user_edit_saves(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
        tmp_path: Any,
    ) -> None:
        import json

        from cue_sheet.app import CueSheetApp
        from cue_sheet.utils import cli_args
        from cue_sheet.utils import config as prefs

        music = tmp_path / "music"
        music.mkdir()
        prefs.save_sheet_file("D:/saved/album.cue")
        prefs.save_album_title("Saved Album")
        prefs.save_album_artist("Saved Artist")
        before = json.loads(isolated_preferences.read_text(encoding="utf-8"))
        before.pop("last_directory", None)
        before.pop("cue_sheet_window", None)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "Cue_Sheet_Generator.pyw",
                str(music),
                "--dry",
                "--output",
                "D:/run/run.cue",
                "--album-title",
                "Run Album",
                "--album-artist",
                "",
            ],
        )
        parsed = cli_args.parse()
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = CueSheetApp(top, parsed=parsed)
            top.update_idletasks()
            top.update()
            assert app.folder_path.get() == str(music)
            assert app.run_mode.get() == "Dry Run"
            assert app.output_path.get() == "D:/run/run.cue"
            assert app.album_title.get() == "Run Album"
            assert app.album_artist.get() == ""
            after = json.loads(isolated_preferences.read_text(encoding="utf-8"))
            after.pop("last_directory", None)
            after.pop("cue_sheet_window", None)
            assert after == before

            app.output_path.set("D:/user/album.cue")
            app.album_title.set("User Album")
            app.album_artist.set("User Artist")
        finally:
            destroy_tk_tree(top)
        assert prefs.load_sheet_file() == "D:/user/album.cue"
        assert prefs.load_album_title() == "User Album"
        assert prefs.load_album_artist() == "User Artist"


def _build_pitch_time_card(parent: tk.Frame) -> tk.Frame:
    """Build the Pitch / Time card with the state it reads."""
    from master_driver.ui.cards import pitch_time_card

    state = SimpleNamespace(
        module_toggles={"pitch_time": tk.BooleanVar(master=parent, value=True)},
        pitch_time_mode=tk.StringVar(master=parent, value="tempo"),
        pitch_time_rate=tk.StringVar(master=parent, value="1"),
        pitch_time_semitones=tk.StringVar(master=parent, value="0"),
    )
    frame = tk.Frame(parent)
    frame.pack()
    pitch_time_card.build(frame, state)  # type: ignore[arg-type]
    return frame


def _build_pitch_time_window(
    parent: tk.Frame,
    monkeypatch: pytest.MonkeyPatch,
    parsed: Any = None,
) -> tuple[tk.Toplevel, Any]:
    """Build the real Pitch / Time window into a Toplevel below *parent*."""
    from pitch_time.app import PitchTimeApp

    monkeypatch.setattr(sys, "argv", ["Pitch_Time.pyw"])
    top = tk.Toplevel(parent)
    top.withdraw()
    app = PitchTimeApp(top, parsed=parsed)
    return top, app


class TestPitchTimeParity:
    """W4-12: the Pitch / Time window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from pitch_time.core import parameters as pitch_parameters

        specs = pitch_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_PITCH_TIME
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_PITCH_TIME
        ]
        assert [spec.default for spec in specs] == [
            control.default for control in EXPECTED_PITCH_TIME
        ]
        assert specs[0].display_values() == ("Tempo", "Pitch")
        assert specs[0].stored_values() == ("tempo", "pitch")
        assert [spec.saved_key for spec in specs] == [
            "pitch_time_mode",
            "pitch_time_rate",
            "pitch_time_semitones",
        ]
        assert (specs[1].minimum, specs[1].maximum, specs[1].step) == (
            0.25,
            4.0,
            0.05,
        )
        assert (specs[2].minimum, specs[2].maximum, specs[2].step) == (
            -24.0,
            24.0,
            0.1,
        )
        assert pitch_parameters.STATE_VARIABLES == {
            "mode": "pitch_time_mode",
            "rate": "pitch_time_rate",
            "semitones": "pitch_time_semitones",
        }
        assert pitch_parameters.WINDOW_VARIABLES == {
            "mode": "transform_mode",
            "rate": "rate_var",
            "semitones": "semitones_var",
        }
        assert pitch_parameters.LAUNCHER_FIELDS == {
            "rate": "rate",
            "semitones": "semitones",
        }
        assert pitch_parameters.EXTERNAL_CARD_SETTINGS == (
            "pitch_time_mode",
            "pitch_time_rate",
            "pitch_time_semitones",
        )
        assert pitch_parameters.CARD_SETTING_ALIASES == {
            "pitch_time_mode": "pitch_time_mode",
            "pitch_time_rate": "pitch_time_rate",
            "pitch_time_semitones": "pitch_time_semitones",
        }

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from pitch_time import cli as pitch_cli
        from pitch_time.core import parameters as pitch_parameters
        from pitch_time.core.models import PitchTimeSettings
        from pitch_time.utils.cli_args import PitchTimeArgs

        args = PitchTimeArgs()
        assert args.rate == pitch_parameters.DEFAULT_RATE_TEXT
        assert args.semitones == pitch_parameters.DEFAULT_SEMITONES_TEXT
        assert args.rate_given is False
        assert args.semitones_given is False
        assert args.run_mode_given is False
        settings = PitchTimeSettings()
        assert settings.mode == pitch_parameters.MODE.default
        assert settings.rate == float(pitch_parameters.RATE.default)
        assert settings.semitones == float(pitch_parameters.SEMITONES.default)
        params = {param.name: param for param in pitch_cli.pitchtime.params}
        assert params["rate"].default is None
        assert params["semitones"].default is None

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        top, app = _build_pitch_time_window(parent, monkeypatch)
        try:
            shared = [control for control in _controls(top) if control.label]
            assert shared == list(EXPECTED_PITCH_TIME)
            radios = [
                widget
                for widget in _all_descendants(top)
                if isinstance(widget, tk.Radiobutton)
            ]
            assert [str(widget.cget("text")) for widget in radios] == [
                "Tempo",
                "Pitch",
            ]
            labels = _label_texts(top)
            assert "Tempo (rate)" not in labels
            assert "Pitch (semitones)" not in labels
            for text in (
                "Change:",
                "Tempo rate (factor):",
                "Pitch shift (semitones):",
            ):
                caption = next(
                    widget
                    for widget in _all_descendants(top)
                    if isinstance(widget, tk.Label) and str(widget.cget("text")) == text
                )
                assert int(caption.cget("width")) == 22
            assert any(
                isinstance(widget, tk.Label)
                and str(widget.cget("text")).startswith("Setting: ")
                for widget in _all_descendants(top)
            )
            assert app.controls_panel is not None
        finally:
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        frame = _build_pitch_time_card(parent)
        assert _controls(frame) == list(EXPECTED_PITCH_TIME)
        radios = [
            widget
            for widget in _all_descendants(frame)
            if isinstance(widget, tk.Radiobutton)
        ]
        assert [str(widget.cget("text")) for widget in radios] == ["Tempo", "Pitch"]
        labels = _label_texts(frame)
        assert "Tempo (rate)" not in labels
        assert "Pitch (semitones)" not in labels
        assert not any(label.startswith("Setting: ") for label in labels)
        for text in (
            "Change:",
            "Tempo rate (factor):",
            "Pitch shift (semitones):",
        ):
            captions = [
                widget
                for widget in _all_descendants(frame)
                if isinstance(widget, tk.Label) and str(widget.cget("text")) == text
            ]
            assert len(captions) == 1
            assert int(captions[0].cget("width")) == 22

    def test_a_silent_launch_keeps_saved_values_and_live_mode(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
    ) -> None:
        from pitch_time.utils import config as prefs

        prefs.save_mode("pitch")
        prefs.save_rate("1.5")
        prefs.save_semitones("-4")
        top, app = _build_pitch_time_window(parent, monkeypatch)
        try:
            assert app.transform_mode.get() == "pitch"
            assert app.rate_var.get() == "1.5"
            assert app.semitones_var.get() == "-4"
            assert app.run_mode.get() == "Live Update"
        finally:
            destroy_tk_tree(top)

    def test_launcher_overrides_are_run_only_and_a_user_edit_saves(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
        tmp_path: Any,
    ) -> None:
        import json

        from pitch_time.app import PitchTimeApp
        from pitch_time.utils import cli_args
        from pitch_time.utils import config as prefs

        music = tmp_path / "music"
        music.mkdir()
        prefs.save_mode("pitch")
        prefs.save_rate("1.5")
        prefs.save_semitones("-4")
        before = json.loads(isolated_preferences.read_text(encoding="utf-8"))
        before.pop("last_directory", None)
        before.pop("pitch_time_window", None)
        monkeypatch.setattr(
            sys,
            "argv",
            ["Pitch_Time.pyw", str(music), "--rate", "1.25", "--dry"],
        )
        parsed = cli_args.parse()
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = PitchTimeApp(top, parsed=parsed)
            top.update_idletasks()
            top.update()
            assert app.folder_path.get() == str(music)
            assert app.run_mode.get() == "Dry Run"
            assert app.transform_mode.get() == "tempo"
            assert app.rate_var.get() == "1.25"
            assert app.semitones_var.get() == "-4"
            after = json.loads(isolated_preferences.read_text(encoding="utf-8"))
            after.pop("last_directory", None)
            after.pop("pitch_time_window", None)
            assert after == before

            app.transform_mode.set("pitch")
            app.rate_var.set("1.750")
            app.semitones_var.set("-2.5")
        finally:
            destroy_tk_tree(top)
        assert prefs.load_mode() == "pitch"
        assert prefs.load_rate() == "1.75"
        assert prefs.load_semitones() == "-2.5"


class TestLibraryStatisticsParity:
    """W4-9: the Library Statistics window and card share one parameter set."""

    def test_the_shared_definition_matches_the_canonical_contract(self) -> None:
        from library_stats.core import parameters as library_parameters

        specs = library_parameters.PARAMETERS
        assert [spec.label for spec in specs] == [
            control.label for control in EXPECTED_LIBRARY_STATS
        ]
        assert [spec.kind for spec in specs] == [
            control.kind for control in EXPECTED_LIBRARY_STATS
        ]
        assert [spec.default for spec in specs] == [
            control.default for control in EXPECTED_LIBRARY_STATS
        ]
        assert specs[0].display_values() == (
            "Incremental Scan",
            "Full Scan",
            "Direct Scan",
        )
        assert [spec.saved_key for spec in specs] == [
            "library_stats_incremental",
            "library_stats_export_csv",
            "library_stats_export_json",
            "library_stats_export_m3u",
            "library_stats_export_html",
            "library_stats_export_rekordbox",
            "library_stats_camelot",
        ]
        assert library_parameters.STATE_VARIABLES == {
            "mode": "library_stats_incremental",
            "export_csv": "library_stats_export_csv",
            "export_json": "library_stats_export_json",
            "export_m3u": "library_stats_export_m3u",
            "export_html": "library_stats_export_html",
            "export_rekordbox": "library_stats_export_rekordbox",
            "camelot": "library_stats_camelot",
        }
        assert library_parameters.WINDOW_VARIABLES == {
            "mode": "scan_mode",
            "export_csv": "export_csv_var",
            "export_json": "export_json_var",
            "export_m3u": "export_m3u_var",
            "export_html": "export_html_var",
            "export_rekordbox": "export_rekordbox_var",
            "camelot": "_camelot_var",
        }
        assert list(library_parameters.EXPORT_FILES) == [
            "export_csv",
            "export_json",
            "export_m3u",
            "export_html",
            "export_rekordbox",
        ]
        assert [
            (dialog.title, dialog.extension)
            for dialog in library_parameters.EXPORT_FILES.values()
        ] == [
            ("Export Library Statistics as CSV", ".csv"),
            ("Export Library Statistics as JSON", ".json"),
            ("Export the library as an M3U playlist", ".m3u"),
            ("Export Library Statistics as HTML", ".html"),
            ("Export the library as a Rekordbox XML collection", ".xml"),
        ]

    def test_cli_and_dataclass_defaults_come_from_the_shared_specs(self) -> None:
        from library_stats.cli import stats
        from library_stats.core import parameters as library_parameters
        from library_stats.utils.cli_args import LibraryStatsArgs

        args = LibraryStatsArgs()
        assert args.camelot is library_parameters.CAMELOT.default
        assert args.export_csv == library_parameters.EXPORT_CSV.default
        assert args.export_json == library_parameters.EXPORT_JSON.default
        assert args.export_m3u == library_parameters.EXPORT_M3U.default
        assert args.export_html == library_parameters.EXPORT_HTML.default
        assert args.export_rekordbox == library_parameters.EXPORT_REKORDBOX.default
        for spec in library_parameters.PARAMETERS:
            if spec.key == "mode":
                continue
            assert getattr(args, f"{spec.key}_given") is False
        assert args.mode_given is False
        click_defaults = {param.name: param.default for param in stats.params}
        assert click_defaults["camelot"] is bool(library_parameters.CAMELOT.default)
        assert click_defaults["export_csv"] is None
        assert click_defaults["export_json"] is None

    def test_the_window_shows_the_canonical_controls(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
        tmp_path: Any,
    ) -> None:
        top, app, cache = _build_library_stats_window(parent, monkeypatch, tmp_path)
        try:
            shared = [control for control in _controls(top) if control.label]
            assert shared == list(EXPECTED_LIBRARY_STATS)
            labels = _label_texts(top)
            for control in EXPECTED_LIBRARY_STATS:
                if control.kind != "switch":
                    assert control.label in labels
            assert any(
                isinstance(widget, tk.Checkbutton)
                and str(widget.cget("text")) == "Camelot column"
                for widget in _all_descendants(top)
            )
            assert "Export (optional)" not in labels
            assert "Mode:" in labels
            assert app.controls_panel is not None
            assert "Mode:" in _label_texts(app.controls_panel)
            assert tuple(app.controls_panel.mode_combo.cget("values")) == (
                "Dry Run",
                "Live Update",
            )
            assert app.run_mode.get() == "Live Update"
            assert app.scan_mode.get() == "Incremental Scan"
            assert _button_texts(top).count("Browse") == 5
        finally:
            cache.close()
            destroy_tk_tree(top)

    def test_the_card_shows_the_canonical_controls(
        self, parent: tk.Frame, isolated_preferences: Any
    ) -> None:
        frame = _build_library_stats_card(parent)
        assert _controls(frame) == list(EXPECTED_LIBRARY_STATS)
        labels = _label_texts(frame)
        expected_labels = [
            spec.label
            for spec in library_stats_parameters.PARAMETERS
            if spec.kind != "switch"
        ]
        positions = [labels.index(label) for label in expected_labels]
        assert positions == sorted(positions)
        assert "Export (optional)" not in labels
        assert any(
            isinstance(widget, tk.Checkbutton)
            and str(widget.cget("text")) == "Camelot column"
            for widget in _all_descendants(frame)
        )
        from library_stats.ui import rows as library_rows

        captions = [
            widget
            for widget in _all_descendants(frame)
            if isinstance(widget, tk.Label)
            and str(widget.cget("text")) in expected_labels
        ]
        assert len(captions) == len(expected_labels)
        assert {int(widget.cget("width")) for widget in captions} == {
            library_rows.LABEL_WIDTH
        }

    def test_both_surfaces_use_the_shared_export_dialogs(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
        tmp_path: Any,
    ) -> None:
        from library_stats.ui import rows as library_rows

        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(
            library_rows.filedialog,
            "asksaveasfilename",
            lambda **kwargs: calls.append(kwargs) or "",
        )
        top, _app, cache = _build_library_stats_window(parent, monkeypatch, tmp_path)
        try:
            for key in library_stats_parameters.EXPORT_FILES:
                button = _library_stats_export_button(top, key)
                button.invoke()
                dialog = library_stats_parameters.EXPORT_FILES[key]
                assert calls[-1]["title"] == dialog.title
                assert calls[-1]["defaultextension"] == dialog.extension
                assert tuple(calls[-1]["filetypes"]) == dialog.filetypes
        finally:
            cache.close()
            destroy_tk_tree(top)

        calls.clear()
        frame = _build_library_stats_card(parent)
        for key in library_stats_parameters.EXPORT_FILES:
            button = _library_stats_export_button(frame, key)
            button.invoke()
            dialog = library_stats_parameters.EXPORT_FILES[key]
            assert calls[-1]["title"] == dialog.title
            assert calls[-1]["defaultextension"] == dialog.extension

    def test_launcher_overrides_are_run_only_and_a_user_edit_saves(
        self,
        parent: tk.Frame,
        monkeypatch: pytest.MonkeyPatch,
        isolated_preferences: Any,
        tmp_path: Any,
    ) -> None:
        import json

        from library_stats.app import LibraryStatsApp
        from library_stats.utils import cli_args
        from library_stats.utils import config as prefs

        music = tmp_path / "music"
        music.mkdir()
        prefs.save_mode("Full Scan")
        prefs.save_export_csv("D:/saved/library.csv")
        prefs.save_export_json("D:/saved/library.json")
        prefs.save_export_m3u("D:/saved/library.m3u")
        prefs.save_export_html("D:/saved/library.html")
        prefs.save_export_rekordbox("D:/saved/library.xml")
        prefs.save_camelot(True)
        before = json.loads(isolated_preferences.read_text(encoding="utf-8"))
        before.pop("last_directory", None)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "Library_Stats.pyw",
                str(music),
                "--direct",
                "--dry",
                "--export-csv",
                "",
                "--export-json",
                "D:/run/library.json",
            ],
        )
        parsed = cli_args.parse()
        from library_stats import app as library_app
        from library_stats.library_cache import LibraryCache

        cache = LibraryCache(str(tmp_path / "library_cache.db"))
        monkeypatch.setattr(library_app, "LibraryCache", lambda *a, **k: cache)
        top = tk.Toplevel(parent)
        top.withdraw()
        try:
            app = LibraryStatsApp(top, parsed=parsed)
            top.update_idletasks()
            top.update()
            assert app.folder_path.get() == str(music)
            assert app.run_mode.get() == "Dry Run"
            assert app.scan_mode.get() == "Direct Scan"
            assert app._use_cache.get() is False
            assert app.export_csv_var.get() == ""
            assert app.export_json_var.get() == "D:/run/library.json"
            assert app.export_m3u_var.get() == "D:/saved/library.m3u"
            assert app.export_html_var.get() == "D:/saved/library.html"
            assert app.export_rekordbox_var.get() == "D:/saved/library.xml"
            assert app._camelot_var.get() is True
            after = json.loads(isolated_preferences.read_text(encoding="utf-8"))
            after.pop("last_directory", None)
            after.pop("library_stats_window", None)
            assert after == before

            app.scan_mode.set("Incremental Scan")
            app.export_csv_var.set("D:/user/library.csv")
            app.export_html_var.set("")
            app._camelot_var.set(False)
        finally:
            cache.close()
            destroy_tk_tree(top)
        assert prefs.load_mode() == "Incremental Scan"
        assert prefs.load_export_csv() == "D:/user/library.csv"
        assert prefs.load_export_json() == "D:/saved/library.json"
        assert prefs.load_export_m3u() == "D:/saved/library.m3u"
        assert prefs.load_export_html() == ""
        assert prefs.load_export_rekordbox() == "D:/saved/library.xml"
        assert prefs.load_camelot() is False


def _build_audio_refinery_standalone(
    parent: tk.Frame,
) -> tuple[tk.Frame, dict[str, Any]]:
    """Build the standalone Audio Refinery Setup tab and return host and state."""
    from audio_refinery.core.models import StageConfig
    from audio_refinery.ui import setup_tab

    host = tk.Frame(parent)
    host.pack(fill="both", expand=True)
    state = setup_tab.build(
        parent=host,
        source_path=tk.StringVar(master=host),
        output_path=tk.StringVar(master=host),
        config=StageConfig(),
        on_browse_src=lambda: None,
        on_browse_out=lambda: None,
        on_start=lambda: None,
        on_reset=lambda: None,
        embedded=False,
    )
    return host, state


def _build_audio_refinery_embedded(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> tuple[tk.Frame, dict[str, Any]]:
    """Build the real Master Driver REFINE tab with fresh settings."""
    from audio_refinery.core.models import StageConfig
    from master_driver.state.app_state import AppState
    from master_driver.ui import refinery_tab

    monkeypatch.setattr(refinery_tab, "_load_settings", lambda: StageConfig())
    host = tk.Frame(parent)
    host.pack(fill="both", expand=True)
    state = AppState(master=host)
    _launch_btn, _config, setup_state = refinery_tab.build(
        parent=host,
        state=state,
        on_run=lambda: None,
        on_open_refinery=lambda: None,
    )
    return host, setup_state


def _stage_mode_combos(root_widget: tk.Misc) -> list[ttk.Combobox]:
    """Return the three stage-mode comboboxes under *root_widget*."""
    return [
        widget
        for widget in _all_descendants(root_widget)
        if isinstance(widget, ttk.Combobox)
        and _row_label(widget) in {"Execution Mode:", "Select Mode:"}
    ]


class TestAudioRefineryParity:
    """W5-1: the embedded REFINE tab matches the standalone Setup tab."""

    STAGE_MODE_CONTROLS = (
        Control(
            kind="choice",
            label="Execution Mode:",
            choices=("Dry Run", "Live Update"),
            default="Live Update",
        ),
        Control(
            kind="choice",
            label="Execution Mode:",
            choices=("Dry Run", "Live Update"),
            default="Live Update",
        ),
        Control(
            kind="choice",
            label="Select Mode:",
            choices=("Dry Run", "Normalize", "Lossless Normalize"),
            default="Normalize",
        ),
    )

    def test_embedded_tab_shows_the_three_stage_mode_selectors(
        self, parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        host, state = _build_audio_refinery_embedded(parent, monkeypatch)
        try:
            controls = _controls(state["frame"])
            mode_controls = [
                control
                for control in controls
                if control.kind == "choice"
                and control.label in {"Execution Mode:", "Select Mode:"}
            ]
            assert mode_controls == list(self.STAGE_MODE_CONTROLS)
            combos = _stage_mode_combos(state["frame"])
            assert [str(combo.cget("state")) for combo in combos] == ["disabled"] * 3
        finally:
            destroy_tk_tree(host)

    def test_embedded_tab_matches_the_standalone_setup_tab(
        self, parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        standalone_host, standalone = _build_audio_refinery_standalone(parent)
        embedded_host, embedded = _build_audio_refinery_embedded(parent, monkeypatch)
        try:
            assert _controls(embedded["frame"]) == _controls(standalone["frame"])
            for frame in (embedded["frame"], standalone["frame"]):
                combos = _stage_mode_combos(frame)
                assert [str(combo.cget("state")) for combo in combos] == [
                    "disabled"
                ] * 3
        finally:
            destroy_tk_tree(embedded_host)
            destroy_tk_tree(standalone_host)

    def test_both_surfaces_offer_select_all_and_live_clear_logs(
        self, parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from audio_refinery.core.models import AUTO_STAGES

        standalone_host, standalone = _build_audio_refinery_standalone(parent)
        embedded_host, embedded = _build_audio_refinery_embedded(parent, monkeypatch)
        try:
            for state in (standalone, embedded):
                panel = state["controls_panel"]
                checkboxes = [
                    widget
                    for widget in _all_descendants(panel.control_strip)
                    if isinstance(widget, tk.Checkbutton)
                    and str(widget.cget("text")) == "SELECT ALL"
                ]
                assert len(checkboxes) == 1
                assert checkboxes[0].grid_info()["column"] == 0
                assert str(panel.clear_logs_btn.cget("state")) == "normal"
                registry = state["auto_registry"]
                state["apply_auto_stages"](list(AUTO_STAGES))
                state["select_all_var"].set(True)
                state["select_all_toggle"]()
                state["select_all_var"].set(False)
                state["select_all_toggle"]()
                assert state["select_all_var"].get() is False
                assert registry["_bulk_var"].get() is False
                for stage in AUTO_STAGES:
                    assert registry[stage]["var"].get() is False
        finally:
            destroy_tk_tree(embedded_host)
            destroy_tk_tree(standalone_host)


class TestLiveToolExternalCardSettings:
    """Audit: every live tool's parameter variables live in the shared store."""

    @pytest.mark.parametrize(
        ("module_name", "credentials"),
        [
            ("track_splitter.core.parameters", set()),
            ("metadata_scrubber.core.parameters", set()),
            ("replaygain_analyzer.core.parameters", set()),
            ("album_genre_tagger.core.parameters", set()),
            ("genre_sync.core.parameters", set()),
            ("restoration.core.parameters", set()),
            ("album_art_sync.core.parameters", set()),
            ("bpm_analyzer.core.parameters", set()),
            ("key_detector.core.parameters", set()),
            ("lyrics_manager.core.parameters", set()),
            ("mood_analyzer.core.parameters", set()),
            ("tempo_analyzer.core.parameters", set()),
            ("channel_tools.core.parameters", set()),
            ("album_art_normalizer.core.parameters", set()),
            ("file_reorganizer.core.parameters", set()),
            ("music_format_converter.core.parameters", set()),
            (
                "audio_fingerprinter.core.parameters",
                {"fingerprinter_api_key", "fingerprinter_mb_token"},
            ),
            ("cd_ripper.core.parameters", set()),
            ("tag_field_updater.core.parameters", set()),
            ("audio_joiner.core.parameters", set()),
            ("stem_separator.core.parameters", set()),
            ("spectral_viewer.core.parameters", set()),
            ("duplicate_finder.core.parameters", set()),
            ("library_stats.core.parameters", set()),
            ("artwork_extractor.core.parameters", set()),
            ("asx_extractor.core.parameters", set()),
            ("cue_sheet.core.parameters", set()),
            ("pitch_time.core.parameters", set()),
            ("waveform_editor.core.parameters", set()),
        ],
    )
    def test_every_parameter_variable_is_external(
        self, module_name: str, credentials: set[str]
    ) -> None:
        from importlib import import_module

        module = import_module(module_name)
        state_vars = module.STATE_VARIABLES
        external = set(module.EXTERNAL_CARD_SETTINGS)
        aliases = getattr(module, "CARD_SETTING_ALIASES", {})
        assert external == set(state_vars.values()) - credentials
        specs = list(module.PARAMETERS)
        if hasattr(module, "TRACKS"):
            specs.append(module.TRACKS)
        for spec in specs:
            state_var = state_vars[spec.key]
            if state_var in credentials:
                continue
            assert state_var in external
            assert aliases.get(state_var, state_var) == spec.saved_key

    def test_the_shared_param_validation_rejects_bad_defaults(self) -> None:
        from audio_suite_shared.parameter_spec import Choice, ParameterSpec

        with pytest.raises(ValueError):
            ParameterSpec(
                key="bad",
                label="Bad:",
                kind="choice",
                default="missing",
                choices=(Choice(label="Shown", stored="other"),),
            )
        with pytest.raises(ValueError):
            ParameterSpec(
                key="bad",
                label="Bad:",
                kind="slider",
                default=50,
                minimum=0,
                maximum=10,
                step=5,
            )


class TestFloorTkAnnotations:
    """The 3.11 floor cannot subscript tkinter classes at runtime."""

    def test_tk_annotations_are_quoted_for_the_floor(self) -> None:
        """Unquoted ``tk.Event[...]`` annotations crash Python 3.11 card builds."""
        root = Path(__file__).resolve().parent.parent
        skip = frozenset(
            {
                ".git",
                ".venv",
                "__pycache__",
                ".mypy_cache",
                ".pytest_cache",
                "build",
                "dist",
                "packaging",
                "documentation",
            }
        )
        offenders: list[str] = []
        scanned = 0
        for current, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(name for name in dirnames if name not in skip)
            for filename in sorted(filenames):
                if not filename.endswith(".py"):
                    continue
                path = Path(current) / filename
                relative = path.relative_to(root)
                relative_name = relative.as_posix()
                scanned += 1
                tree = ast.parse(
                    path.read_text(encoding="utf-8"), filename=relative.as_posix()
                )
                future = any(
                    isinstance(node, ast.ImportFrom)
                    and node.module == "__future__"
                    and any(alias.name == "annotations" for alias in node.names)
                    for node in tree.body
                )
                if future:
                    continue
                tk_names: set[str] = set()
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            if alias.name == "tkinter" or alias.name.startswith(
                                "tkinter."
                            ):
                                tk_names.add(alias.asname or alias.name.split(".")[0])
                    elif isinstance(node, ast.ImportFrom):
                        module = node.module or ""
                        if module == "tkinter" or module.startswith("tkinter."):
                            tk_names.update(
                                alias.asname or alias.name
                                for alias in node.names
                                if alias.name != "*"
                            )
                for node in ast.walk(tree):
                    annotations: list[ast.expr] = []
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        arguments = node.args
                        every = [
                            *arguments.posonlyargs,
                            *arguments.args,
                            *arguments.kwonlyargs,
                            *([arguments.vararg] if arguments.vararg else []),
                            *([arguments.kwarg] if arguments.kwarg else []),
                        ]
                        annotations.extend(
                            argument.annotation
                            for argument in every
                            if argument.annotation is not None
                        )
                        if node.returns is not None:
                            annotations.append(node.returns)
                    elif isinstance(node, ast.AnnAssign):
                        annotations.append(node.annotation)
                    for annotation in annotations:
                        for subscript in ast.walk(annotation):
                            if not isinstance(subscript, ast.Subscript):
                                continue
                            value = subscript.value
                            parts: list[str] = []
                            while isinstance(value, ast.Attribute):
                                parts.append(value.attr)
                                value = value.value
                            if not isinstance(value, ast.Name):
                                continue
                            parts.append(value.id)
                            dotted = ".".join(reversed(parts))
                            if dotted.partition(".")[0] in tk_names:
                                offenders.append(
                                    f"{relative_name}:{subscript.lineno}: {dotted}"
                                )
        assert scanned >= 600, (
            f"scanned only {scanned} Python modules - the walk is broken"
        )
        assert not offenders, (
            "unquoted tkinter generic annotations are not subscriptable at "
            "runtime on Python 3.11 (add quotes or "
            "`from __future__ import annotations`):\n  " + "\n  ".join(offenders)
        )
