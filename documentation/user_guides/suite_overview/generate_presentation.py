"""Generate the AudioSuite-Pro new-user presentation (.pptx).

Builds a guided tour of the suite for new users: what the suite is, the
three-stage map, every tool grouped by category, format support, and
where to go for detail. The prose is written here, in the slide builders
below; there is no Markdown source because a slide layout is code rather
than prose (PLAN_docs_consolidation D20).

Usage:
    python documentation/user_guides/suite_overview/generate_presentation.py

Changed in 4.1.0: the Spectral Viewer slide names the export folder, time
window, frequency ceiling, colour range, FFT size and colour map (W4-7).
Changed in 4.1.0: the Artwork Extractor slide names the canonical Include
subfolders scope (W4-10).

Changed in 2.9.0: the Refinery slide names its seven stages, and Best Audio is
described there instead of the retired five-stage flow; the format claims the
2.1.7 expansion left behind ("nine suite formats", the converter's "16
total", WMA for the Tag Field Updater) are corrected, and the launcher count
is 29 more beside the three named.

Changed in 2.1.0: the closing slide points at the pages that now own the
content it used to name (the Suite Overview,
``documentation/docs/resilience.md`` and the security page); the three orphan
guides it referenced were retired.

Changed in 2.3.0: the tool count and the format table are read/sized from the
manifest, so Duplicate Finder and Restoration (Declip) appear without a slide
edit; the closing slide's count uses ``TOOL_COUNT`` instead of a literal.

Changed in 2.1.5: the deck covers all 30 tools. Tag Editor, Stem Separator,
Spectral Viewer was missing from every slide, the format
matrix and the task chooser; they now have their own two slides plus matrix and
chooser rows, and ``tests/test_suite_docs_tool_coverage.py`` fails if any
first-party tool is missing from the deck again. The tool count the first two
slides quote now comes from the tool manifest (``TOOL_COUNT``), because both
said 26 while the suite shipped 30.

Changed in 1.1.0: the Audio Enhancer slide now names all four presets and
describes the Custom DSP editor window instead of the old inline sliders.

Changed in 2.1.7: the closing slide names paths inside ``documentation/``.


Changed in 2.3.1: the deck was rebuilt for the 27-tool suite. The five
retired tools lost their format rows, their two dedicated slides (the
Repair Workhorses and the UTIL audio-altering cards), their chooser and
pipeline labels - which now name the Refinery stages instead - and the
remaining slides are renumbered so the footers stay consecutive. The
committed ``.pptx`` was regenerated from this script, which is the only
way it changes: ``TOOL_COUNT`` reads the manifest, so the deck's counts
were 32 against a 27-tool suite until the file was rebuilt.

Changed in 2.4.1: the format-matrix slide reports the sixteen suite
containers.
Changed in 2.5.0: the deck names the Track Splitter (F-E4).
Changed in 2.6.0: the format matrix names the CUE Sheet Generator (F-E8).

Changed in 3.7.0: the Stem Separator rows and card name the six-stem model,
two-stem mode and WAV/FLAC output (WP-6). WMA/ASF joins the taggable format
notes: the Metadata Scrubber refuses raw AAC only, the Tag Editor, Genre Sync
and Tag Field Updater cover WMA, and the Album Genre Tagger and Album Art
Synchronizer rows name it (WP-7). The Tag Editor card names custom fields,
multi-value lists, lyrics and artwork (WP-7 stage 2).

Changed in 2.8.0: the deck's tool prose and counts follow the 32-tool registry.

Changed in 3.0.0: Spectral Repair joins the format table and the single-file
slide, and the counts follow the 33-tool registry.

Changed in 3.4.0: the deck describes the current app - the Master Driver's
fourth Settings tab, the full pipeline order (EQ, Dynamics and the Plugins
chain included), Mood Analyzer's subfolder switch, the Album Art Sync and
Lyrics Manager order, the real launch button names, and the current format
lists for the Metadata Scrubber and Tag Field Updater.

Changed in 3.6.0: the Waveform Editor joins the format table and the task
chooser, and the launcher line names "30 more" (WP-1).

Changed in 3.6.0: the deck follows the five-tab Master Driver (D23).  Undo Tag
Edits leaves the UTIL maintenance slide for its own UNDO slide, Tag Field
Updater moves from the ENRICH genre slide to the UTIL maintenance slide, and
the ten utilities without a tour card gain one: Waveform Editor, Spectral
Repair, Restoration (Declip), Channel Tools, Pitch / Time, Duplicate Finder,
Artwork Extractor, CUE Sheet Generator, Audio Joiner and Track Splitter.  The
Master Driver slide, the map and the Getting Started slide name the UNDO tab,
and the footers are renumbered.

Changed in 3.6.0: the Spectral Repair card names multiple regions, the
harmonic heal method and the looped before/after preview (WP-2).

Changed in 3.8.0: the Tag Editor card says a quick read fills the grid in place
inside Setup when a folder already holds files (D51), and that every
tag-changing action is a tick box run by EXECUTE TAG REQUESTS (D52).

Changed in 3.6.0: the Restoration card names ordered stage chains and measured
diagnosis (WP-3).

Changed in 3.8.0: the ReplayGain Analyzer card names Opus R128 gain tags and
the Auto/ReplayGain/R128 Tag format choice (plan WP-11).

Changed in 4.1.0: the Restoration (Declip) card names the ordered Stages list
editor and measured diagnosis, and no longer mentions named chain presets; the
window, card and CLI share one parameter definition (plan W4-1).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.slide import Slide
from pptx.table import _Cell
from pptx.text.text import _Paragraph, _Run
from pptx.util import Inches, Pt

from audio_suite_shared.tool_plugin import get_registry

# Changed in 2.5.0: the per-tool table gains Channel Tools (F-E6).
# Changed in 3.2.0: the retired mood batch tagger leaves the format table and
# the task chooser, and Mood Analyzer's subfolder switch is the whole-library
# answer (REC-5).
OUTPUT = Path(__file__).resolve().parent / "AudioSuite-Pro_New_User_Presentation.pptx"

#: How many tools the deck says the suite has.  Read from the tool manifest
#: rather than typed here: the slide said 26 while the suite shipped 30, and a
#: number written as prose cannot notice a new tool.
TOOL_COUNT = len(get_registry().first_party)

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

NAVY = RGBColor(0x1F, 0x38, 0x64)
INK = RGBColor(0x2E, 0x2E, 0x2E)
GREY_TEXT = RGBColor(0x5A, 0x5A, 0x5A)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_BLUE = RGBColor(0xBD, 0xD7, 0xEE)

REFINE = RGBColor(0xC5, 0x5A, 0x11)
ENRICH = RGBColor(0x0F, 0x76, 0x6E)
UTIL = RGBColor(0x2E, 0x75, 0xB6)
REFINE_LIGHT = RGBColor(0xFB, 0xEE, 0xE3)
ENRICH_LIGHT = RGBColor(0xE2, 0xF1, 0xEF)
UTIL_LIGHT = RGBColor(0xE7, 0xF0, 0xF9)
CARD_GREY = RGBColor(0xF2, 0xF2, 0xF2)
ROW_ALT = RGBColor(0xF7, 0xF7, 0xF7)

FONT = "Segoe UI"

YES = "\u2713"
NO = "\u2014"


@dataclass(frozen=True)
class Line:
    """A single paragraph rendered inside a text box or card."""

    text: str
    size: int = 14
    bold: bool = False
    italic: bool = False
    color: RGBColor = INK
    font: str = FONT
    space_after: int = 6
    marker: str = ""
    lead: str = ""
    accent: RGBColor = NAVY
    align: PP_ALIGN = PP_ALIGN.LEFT


def _style(
    run: _Run,
    size: int,
    *,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor = INK,
    font: str = FONT,
) -> None:
    """Apply font styling to a run."""
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    run.font.name = font


def _render_paragraph(para: _Paragraph, line: Line) -> None:
    para.alignment = line.align
    para.space_after = Pt(line.space_after)
    if line.marker:
        run = para.add_run()
        run.text = line.marker + "  "
        _style(run, line.size, bold=True, color=line.accent)
    if line.lead:
        run = para.add_run()
        run.text = line.lead + "  "
        _style(run, line.size, bold=True, color=line.accent)
    run = para.add_run()
    run.text = line.text
    _style(run, line.size, bold=line.bold, italic=line.italic, color=line.color)


def new_slide(prs: Presentation) -> Slide:
    """Add a blank slide and return it."""
    return prs.slides.add_slide(prs.slide_layouts[6])


def add_textbox(
    slide: Slide,
    left: float,
    top: float,
    width: float,
    height: float,
    lines: list[Line],
    *,
    anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
) -> None:
    """Add a text box rendering one paragraph per Line."""
    box = slide.shapes.add_textbox(
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for idx, line in enumerate(lines):
        para = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        _render_paragraph(para, line)


def add_card(
    slide: Slide,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    body: list[Line],
    accent: RGBColor,
    fill: RGBColor,
    *,
    title_size: int = 15,
    body_size: int = 12,
) -> None:
    """Add a rounded-rectangle card with a colored title and bullet body."""
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = accent
    shape.line.width = Pt(1.25)
    shape.shadow.inherit = False
    shape.adjustments[0] = 0.05
    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = Inches(0.18)
    tf.margin_right = Inches(0.15)
    tf.margin_top = Inches(0.12)
    tf.margin_bottom = Inches(0.1)
    title_para = tf.paragraphs[0]
    title_para.space_after = Pt(6)
    run = title_para.add_run()
    run.text = title
    _style(run, title_size, bold=True, color=accent)
    for line in body:
        para = tf.add_paragraph()
        _render_paragraph(para, replace(line, size=body_size, accent=accent))


def add_flow(
    slide: Slide,
    left: float,
    top: float,
    width: float,
    height: float,
    steps: list[str],
    accent: RGBColor,
) -> None:
    """Add a left-to-right chevron flow of stage names."""
    overlap = 0.18
    count = len(steps)
    step_w = (width + overlap * (count - 1)) / count
    for i, step in enumerate(steps):
        shape_kind = MSO_SHAPE.PENTAGON if i == 0 else MSO_SHAPE.CHEVRON
        shape = slide.shapes.add_shape(
            shape_kind,
            Inches(left + i * (step_w - overlap)),
            Inches(top),
            Inches(step_w),
            Inches(height),
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = accent
        shape.line.fill.background()
        shape.shadow.inherit = False
        tf = shape.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.14)
        tf.margin_right = Inches(0.04)
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        para = tf.paragraphs[0]
        para.alignment = PP_ALIGN.CENTER
        run = para.add_run()
        run.text = step
        _style(run, 13, bold=True, color=WHITE)


def add_title(
    slide: Slide,
    title: str,
    subtitle: str | None = None,
    accent: RGBColor = NAVY,
) -> None:
    """Add the slide title with a colored accent bar."""
    bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.3), Inches(0.44), Inches(0.09), Inches(0.5)
    )
    bar.fill.solid()
    bar.fill.fore_color.rgb = accent
    bar.line.fill.background()
    bar.shadow.inherit = False
    lines = [Line(title, size=27, bold=True, color=NAVY, space_after=2)]
    if subtitle:
        lines.append(
            Line(subtitle, size=13, italic=True, color=GREY_TEXT, space_after=0)
        )
    add_textbox(slide, 0.55, 0.38, 12.4, 1.0, lines)


def add_footer(slide: Slide, number: int) -> None:
    """Add the suite name (left) and slide number (right)."""
    add_textbox(
        slide,
        0.55,
        7.14,
        6.0,
        0.3,
        [
            Line(
                "AudioSuite-Pro - New User Tour", size=9, color=GREY_TEXT, space_after=0
            )
        ],
    )
    add_textbox(
        slide,
        11.9,
        7.14,
        0.9,
        0.3,
        [
            Line(
                str(number),
                size=9,
                color=GREY_TEXT,
                align=PP_ALIGN.RIGHT,
                space_after=0,
            )
        ],
    )


def add_divider(
    prs: Presentation,
    label: str,
    title: str,
    subtitle: str,
    accent: RGBColor,
) -> None:
    """Add a full-bleed colored section divider."""
    slide = new_slide(prs)
    bg = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), SLIDE_W, SLIDE_H
    )
    bg.fill.solid()
    bg.fill.fore_color.rgb = accent
    bg.line.fill.background()
    bg.shadow.inherit = False
    rule = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.95), Inches(2.55), Inches(2.2), Inches(0.045)
    )
    rule.fill.solid()
    rule.fill.fore_color.rgb = WHITE
    rule.line.fill.background()
    rule.shadow.inherit = False
    lines = [
        Line(label.upper(), size=15, bold=True, color=LIGHT_BLUE, space_after=10),
        Line(title, size=38, bold=True, color=WHITE, space_after=12),
        Line(subtitle, size=16, color=LIGHT_BLUE, space_after=0),
    ]
    add_textbox(slide, 0.95, 2.85, 11.4, 3.0, lines)


def _fill_cell(
    cell: _Cell,
    text: str,
    *,
    size: int,
    bold: bool = False,
    color: RGBColor = INK,
    fill: RGBColor | None = None,
    align: PP_ALIGN = PP_ALIGN.LEFT,
) -> None:
    """Write styled text into a table cell."""
    if fill is not None:
        cell.fill.solid()
        cell.fill.fore_color.rgb = fill
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(0.06)
    cell.margin_right = Inches(0.06)
    cell.margin_top = Inches(0.02)
    cell.margin_bottom = Inches(0.02)
    tf = cell.text_frame
    tf.word_wrap = True
    para = tf.paragraphs[0]
    para.alignment = align
    run = para.add_run()
    run.text = text
    _style(run, size, bold=bold, color=color)


def add_table(
    slide: Slide,
    left: float,
    top: float,
    width: float,
    height: float,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    *,
    font_size: int = 11,
    accent: RGBColor = NAVY,
    center_cols: tuple[int, ...] = (),
) -> None:
    """Add a table with a colored header row and banded body rows."""
    count = len(rows) + 1
    gf = slide.shapes.add_table(
        count, len(headers), Inches(left), Inches(top), Inches(width), Inches(height)
    )
    table = gf.table
    table.first_row = False
    table.horz_banding = False
    for i, width_in in enumerate(col_widths):
        table.columns[i].width = Inches(width_in)
    for i in range(count):
        table.rows[i].height = Inches(height / count)
    for c, header in enumerate(headers):
        _fill_cell(
            table.cell(0, c),
            header,
            size=font_size,
            bold=True,
            color=WHITE,
            fill=accent,
            align=PP_ALIGN.CENTER if c in center_cols else PP_ALIGN.LEFT,
        )
    for r, row in enumerate(rows, start=1):
        fill = WHITE if r % 2 == 1 else ROW_ALT
        for c, value in enumerate(row):
            _fill_cell(
                table.cell(r, c),
                value,
                size=font_size,
                fill=fill,
                align=PP_ALIGN.CENTER if c in center_cols else PP_ALIGN.LEFT,
            )


# ---------------------------------------------------------------------------
# Slide content
# ---------------------------------------------------------------------------

FORMAT_HEADERS = ["Tool", "MP3", "FLAC", "OGG", "M4A", "Opus", "Notes"]

FORMAT_ROWS: list[list[str]] = [
    ["Audio Refinery", YES, YES, YES, YES, YES, "Plus WAV, AIFF/AIF"],
    ["BPM Analyzer", YES, YES, YES, YES, YES, "Plus WAV, AIFF"],
    [
        "Tempo Analyzer",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Plus MP4, WAV, AIFF/AIF - reads native BPM tags",
    ],
    ["Key Detector", YES, YES, YES, YES, YES, "Plus WAV, AIFF/AIF"],
    ["ReplayGain Analyzer", YES, YES, YES, YES, YES, "Plus WAV"],
    [
        "Metadata Scrubber",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Plus WAV, AIFF/AIF, Speex, WavPack, APE, Musepack, DSF, WMA - no AAC",
    ],
    [
        "Album Genre Tagger",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Plus WAV, AIFF/AIF, WMA - format-aware genre tags",
    ],
    ["Genre Sync", YES, YES, YES, YES, YES, "Plus WAV, AIFF/AIF, WMA"],
    [
        "Mood Analyzer",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Plus MP4, WAV, AIFF - signal-based; Include subfolders covers a library tree",
    ],
    ["Album Art Synchronizer", YES, YES, YES, YES, YES, "Plus WAV, AIFF, WMA"],
    [
        "Album Art Normalizer",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Plus WAV, AIFF/AIF",
    ],
    # Changed in 2.6.0: the artwork extraction window (F-E10 follow-up).
    [
        "Artwork Extractor",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Writes each file's embedded cover beside it as cover.jpg or cover.png",
    ],
    [
        "Lyrics Manager",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Plus WAV, AIFF/AIF, WMA",
    ],
    [
        "Tag Field Updater",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Plus WAV, AIFF/AIF, WMA - ASF attributes",
    ],
    [
        "Music Format Converter",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Plus MP4, WMA, AAC, WavPack, Speex, ALAC, WAV, AIFF/AIF - "
        "14 output formats; APE, MPC and DSF are input-only",
    ],
    [
        "CD Ripper",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Output formats only - input is a disc; WAV added",
    ],
    [
        "ASX Playlist Extractor",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Resolves .asx refs to any supported audio format",
    ],
    [
        "Audio Fingerprinter",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Plus WAV, AIFF/AIF - shared suite formats",
    ],
    [
        "Library Statistics",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Read-only tag scan - all shared suite formats",
    ],
    [
        "Track Splitter",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Splits at silent gaps; writes the source's own format and depth",
    ],
    [
        "Audio Joiner",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Joins a folder in a chosen order, with gaps or equal-power crossfades",
    ],
    # Changed in 2.7.0: the per-tool table gains Pitch / Time (F-S4).
    [
        "Pitch / Time",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Changes speed or pitch; keeps the source's rate, depth and tags",
    ],
    [
        "CUE Sheet Generator",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Writes one album.cue for a folder, one FILE block per track",
    ],
    [
        "Channel Tools",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Applies one channel rule in place: mono, dual mono, phase, mid/side, width",
    ],
    # Changed in 3.6.0: the Waveform Editor row (WP-1).
    [
        "Waveform Editor",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Trims, fades, gains and normalises; reads all suite formats "
        "and writes WAV or FLAC",
    ],
    [
        "Undo Tag Edits",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Restores tag snapshots for all suite formats",
    ],
    [
        "Tag Editor",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Plus WAV, AIFF/AIF, WavPack, APE, Musepack, DSF, WMA - every live "
        "write is one undoable batch",
    ],
    [
        "Spectral Viewer",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Read-only: writes PNG spectrograms, never touches the audio",
    ],
    [
        "Spectral Repair",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Edits a selected region and writes the audio back, one undoable step",
    ],
    [
        "Stem Separator",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Plus MP4, WAV, AIFF - reads any suite format, writes WAV or FLAC stems",
    ],
    [
        "Restoration (Declip)",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Repairs clipped peaks, clicks, wow and reverb in place - suite formats",
    ],
    [
        "Duplicate Finder",
        YES,
        YES,
        YES,
        YES,
        YES,
        "Read-only scan: fingerprints the shared formats, never writes audio",
    ],
]

CHOOSER_HEADERS = ["I want to...", "Use"]

CHOOSER_ROWS: list[list[str]] = [
    [
        "Run a full library pipeline hands-off",
        "Master Driver, with Auto-Start and Auto-End enabled",
    ],
    [
        "Clean up vinyl rip clicks and pops",
        "Audio Refinery's Declick stage",
    ],
    [
        "Make all tracks the same loudness, permanently",
        "Audio Refinery's Normalise stage",
    ],
    [
        "Consistent volume without altering the audio",
        "ReplayGain Analyzer - metadata-only and reversible",
    ],
    [
        "Tag BPM for DJ use",
        "BPM Analyzer, then Tempo Analyzer for named tempo markings",
    ],
    [
        "Get mood tags for playlist building",
        "Mood Analyzer - with Include subfolders on, for a whole library tree",
    ],
    [
        "Every player sees a consistent Genre field",
        "Album Genre Tagger first (if from track-level tags), then Genre Sync",
    ],
    ["Find and embed missing album art", "Album Art Synchronizer"],
    ["Rip a physical CD", "CD Ripper (Windows + Administrator rights required)"],
    ["Convert a whole library to a different format", "Music Format Converter"],
    ["Strip out junk tags from rippers/streaming services", "Metadata Scrubber"],
    ["Recover audio referenced by old .asx playlists", "ASX Playlist Extractor"],
    [
        "Remove mains hum or hiss/background noise",
        "Audio Refinery's Reduce Noise stage",
    ],
    [
        "Fix one tag by hand, or apply a spreadsheet of edits",
        "Tag Editor - one field, a bulk change, or a CSV import",
    ],
    ["See what a click or a hum looks like", "Spectral Viewer - PNG spectrograms"],
    [
        "Pull out a vocal or make a karaoke track",
        "Stem Separator - two-stem or six-stem separation",
    ],
    # Changed in 3.6.0: the Waveform Editor chooser row (WP-1).
    [
        "Trim, fade or normalise one recording's waveform",
        "Waveform Editor - audiosuite waveform or the UTIL card",
    ],
]

ENRICH_HEADERS = ["#", "Module", "Why it sits here"]

ENRICH_ROWS: list[list[str]] = [
    [
        "1",
        "Metadata Scrubber",
        "Cleans tag clutter before anything else reads or writes tags",
    ],
    [
        "2",
        "Audio Fingerprinter",
        "AcoustID identification - independent of everything else",
    ],
    [
        "3",
        "ReplayGain Analyzer",
        "Independent loudness analysis - fast, so it runs early",
    ],
    [
        "4",
        "Album Genre Tagger",
        "Consolidates TITLEGENRE into ALBUMGENRE across all supported "
        "formats - before Genre Sync",
    ],
    [
        "5",
        "Genre Sync",
        "Reads the tags Album Genre Tagger just wrote; resolves them into the "
        "standard Genre field (TCON on ID3)",
    ],
    [
        "6",
        "BPM Analyzer",
        "Writes the native BPM tag and BPM_CONFIDENCE - a prerequisite for "
        "Tempo Analyzer",
    ],
    [
        "7",
        "Tempo Analyzer",
        "Reads the BPM tag (must run after BPM Analyzer) and writes a marking "
        "to each format's native tag",
    ],
    [
        "8",
        "Key Detector",
        "Writes TKEY with CAMELOT and KEY_CONFIDENCE beside it",
    ],
    [
        "9",
        "Mood Analyzer",
        "Signal-based heuristic mood tagging - independent of the tag chains",
    ],
    [
        "10",
        "Album Art Sync",
        "Runs after the tag rewrites and before Lyrics Manager, so artwork is "
        "not disturbed by an earlier rewrite",
    ],
    [
        "11",
        "Lyrics Manager",
        "Fetches and embeds lyrics once tag rewrites have settled",
    ],
]

PIPELINE_HEADERS = ["Step", "What happens"]

PIPELINE_ROWS: list[list[str]] = [
    [
        "1 - Integrity validation",
        "Existence, readability, size, magic bytes, decoding, sample rate, "
        "duration, channel checks",
    ],
    ["2 - Load", "Original tags are read and the source audio is decoded"],
    [
        "3 - Declick",
        "Detects and repairs clicks using sensitivity and maximum defect width",
    ],
    [
        "4 - Trim / Fade",
        "Removes silence using a dBFS threshold; optional fade-in and fade-out",
    ],
    ["5 - Reduce Noise", "Optional removal of mains hum and/or broadband noise"],
    [
        "6 - Parametric EQ",
        "Each chosen band boosts or cuts by its gain at its frequency and Q",
    ],
    ["7 - Dynamics", "Compressor and true-peak limiter across the file"],
    ["8 - Enhance", "Mild, Moderate, Aggressive, or Custom DSP preset"],
    [
        "9 - Plugins",
        "Optional VST3/AU chain, rendered in its own worker before the write",
    ],
    ["10 - Export", "Processed audio written once with format-appropriate encoding"],
    [
        "11 - Normalise",
        "Loudness measured; configured LUFS target and tolerance applied",
    ],
    [
        "12 - Finish",
        "Tags restored, undo snapshot recorded, output atomically replaced or created",
    ],
]


def slide_title(prs: Presentation) -> None:
    """Build the dark title slide."""
    slide = new_slide(prs)
    bg = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), SLIDE_W, SLIDE_H
    )
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()
    bg.shadow.inherit = False
    centered = PP_ALIGN.CENTER
    add_textbox(
        slide,
        0.9,
        2.15,
        11.53,
        1.3,
        [
            Line(
                "AudioSuite-Pro",
                size=54,
                bold=True,
                color=WHITE,
                align=centered,
                space_after=0,
            )
        ],
    )
    add_textbox(
        slide,
        0.9,
        3.45,
        11.53,
        0.7,
        [
            Line(
                "One Suite for Your Whole Music Library",
                size=24,
                color=LIGHT_BLUE,
                align=centered,
                space_after=0,
            )
        ],
    )
    add_textbox(
        slide,
        0.9,
        4.25,
        11.53,
        0.5,
        [
            Line(
                "A guided tour for new users",
                size=15,
                color=WHITE,
                align=centered,
                space_after=0,
            )
        ],
    )
    add_textbox(
        slide,
        0.9,
        5.65,
        11.53,
        0.5,
        [
            Line(
                "Process   .   Repair   .   Analyse   .   Tag   .   Convert",
                size=14,
                color=LIGHT_BLUE,
                align=centered,
                space_after=0,
            )
        ],
    )
    chip_w = 1.4
    gap = 0.25
    start_x = (13.333 - (3 * chip_w + 2 * gap)) / 2
    for i, color in enumerate((REFINE, ENRICH, UTIL)):
        chip = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(start_x + i * (chip_w + gap)),
            Inches(6.4),
            Inches(chip_w),
            Inches(0.09),
        )
        chip.fill.solid()
        chip.fill.fore_color.rgb = color
        chip.line.fill.background()
        chip.shadow.inherit = False


def slide_what(prs: Presentation, number: int) -> None:
    """Build the overview-of-the-suite slide."""
    slide = new_slide(prs)
    add_title(slide, "What is AudioSuite-Pro?")
    add_textbox(
        slide,
        0.55,
        1.25,
        12.2,
        2.7,
        [
            Line(
                f"A suite of {TOOL_COUNT} Windows desktop tools for processing, "
                "repairing, analysing and tagging a music library - plus "
                "one Master Driver that ties them all together.",
                size=15,
                space_after=10,
                marker="\u2022",
                accent=NAVY,
            ),
            Line(
                "Every tool is a standalone application you can run on its "
                "own; most are designed to run as steps in a sequence, each "
                "building on tags or audio written by the tool before it.",
                size=15,
                space_after=10,
                marker="\u2022",
                accent=NAVY,
            ),
            Line(
                "The tools are grouped into three broad stages that mirror "
                "how a music library gets built:",
                size=15,
                space_after=0,
                marker="\u2022",
                accent=NAVY,
            ),
        ],
    )
    add_card(
        slide,
        0.55,
        4.2,
        3.9,
        1.65,
        "REFINE",
        [
            Line(
                "Fix the audio itself - declick, trim silence, enhance "
                "tone, normalise loudness."
            )
        ],
        REFINE,
        REFINE_LIGHT,
        body_size=12,
    )
    add_card(
        slide,
        4.75,
        4.2,
        3.9,
        1.65,
        "ENRICH",
        [Line("Analyse and tag - BPM, key, mood, genre, artwork, lyrics.")],
        ENRICH,
        ENRICH_LIGHT,
        body_size=12,
    )
    add_card(
        slide,
        8.95,
        4.2,
        3.9,
        1.65,
        "UTIL",
        [Line("Convert, extract, rip, and maintain - day-to-day library upkeep.")],
        UTIL,
        UTIL_LIGHT,
        body_size=12,
    )
    add_textbox(
        slide,
        0.55,
        6.15,
        12.2,
        0.7,
        [
            Line(
                "Most tools also have a command-line equivalent via the "
                "audiosuite command - and every tool's Help button opens its "
                "own User Guide.",
                size=13,
                italic=True,
                color=GREY_TEXT,
                space_after=0,
            )
        ],
    )
    add_footer(slide, number)


def slide_map(prs: Presentation, number: int) -> None:
    """Build the three-stages-plus-control-centre map slide."""
    slide = new_slide(prs)
    add_title(slide, "The Map: Three Stages + a Control Centre")
    add_card(
        slide,
        0.55,
        1.3,
        6.0,
        2.5,
        "REFINE",
        [
            Line(
                "Fix the audio itself - declick, trim silence, enhance tone, "
                "normalise loudness - before anything is tagged.",
            )
        ],
        REFINE,
        REFINE_LIGHT,
        title_size=17,
        body_size=13,
    )
    add_card(
        slide,
        6.75,
        1.3,
        6.0,
        2.5,
        "ENRICH",
        [
            Line(
                "Analyse and tag - BPM, tempo, key, mood, genre, artwork, "
                "lyrics - modules that read and write tags, several building "
                "on tags written by others.",
            )
        ],
        ENRICH,
        ENRICH_LIGHT,
        title_size=17,
        body_size=13,
    )
    add_card(
        slide,
        0.55,
        4.1,
        6.0,
        2.5,
        "UTIL",
        [
            Line(
                "Convert, extract, rip, and batch-process - day-to-day library "
                "maintenance that doesn't fit neatly into Refine or Enrich.",
            )
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=17,
        body_size=13,
    )
    add_card(
        slide,
        6.75,
        4.1,
        6.0,
        2.5,
        "MASTER DRIVER",
        [
            Line(
                "Ties Refine, Enrich, and Util tools into one window with a "
                "fixed, dependency-aware run order, and gives Undo Tag Edits "
                "its own UNDO tab.",
            )
        ],
        NAVY,
        CARD_GREY,
        title_size=17,
        body_size=13,
    )
    add_footer(slide, number)


def slide_master_driver(prs: Presentation, number: int) -> None:
    """Build the Master Driver - control centre slide."""
    slide = new_slide(prs)
    add_title(slide, "Master Driver - The Control Centre")
    add_textbox(
        slide,
        0.55,
        1.25,
        12.2,
        2.9,
        [
            Line(
                "Point it at a music folder and it runs a configured set "
                "of tools in a fixed, dependency-aware order - no need to "
                f"open {TOOL_COUNT} separate windows.",
                size=14,
                space_after=9,
                marker="\u2022",
                accent=NAVY,
            ),
            Line(
                "Five tabs: REFINE (the Audio Refinery pipeline, embedded), "
                "ENRICH (the tag and metadata modules), UTIL (the remaining "
                "utilities, without Undo Tag Edits), UNDO (Undo Tag Edits on "
                "its own tab), and the gear-button SETTINGS tab for palette, "
                "theme and fonts.",
                size=14,
                space_after=9,
                marker="\u2022",
                accent=NAVY,
            ),
            Line(
                "Auto-Start and Auto-End options on the REFINE, ENRICH and "
                "UTIL tabs enable fully hands-off batch runs; the UNDO tab "
                "only opens Undo Tag Edits.",
                size=14,
                space_after=9,
                marker="\u2022",
                accent=NAVY,
            ),
            Line(
                "Settings are shared with the standalone tools - the "
                "Refinery tab uses the same refinery_settings.json as the "
                "Audio Refinery app.",
                size=14,
                space_after=9,
                marker="\u2022",
                accent=NAVY,
            ),
        ],
    )
    add_card(
        slide,
        0.55,
        4.35,
        12.2,
        2.35,
        "Why the fixed order matters",
        [
            Line(
                "The ENRICH order encodes real data dependencies: Album Genre "
                "Tagger must run before Genre Sync, and BPM Analyzer before "
                "Tempo Analyzer. Run the tools out of order and files missing "
                "their prerequisite tags are silently skipped - partial or "
                "empty results, not a warning dialog. Use Master Driver's "
                "fixed order, or replicate it manually when chaining tools.",
            )
        ],
        REFINE,
        REFINE_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_footer(slide, number)


def slide_refinery(prs: Presentation, number: int) -> None:
    """Build the Audio Refinery combined-pipeline slide."""
    slide = new_slide(prs)
    add_title(
        slide,
        "Audio Refinery - The Combined Pipeline",
        "One file, one decode, seven stages",
        REFINE,
    )
    add_flow(
        slide,
        0.55,
        1.45,
        12.2,
        0.8,
        ["Declick", "Trim", "Reduce Noise", "EQ", "Dynamics", "Enhance", "Normalise"],
        REFINE,
    )
    add_textbox(
        slide,
        0.55,
        2.6,
        12.2,
        4.4,
        [
            Line(
                "Seven stages back-to-back in a single decode/encode pass - "
                "the lowest-quality-loss way to run several tools at once.",
                size=14,
                space_after=9,
                marker="\u2022",
                accent=REFINE,
            ),
            Line(
                "Each stage is independently optional; presets save and "
                "reload the complete stage configuration.",
                size=14,
                space_after=9,
                marker="\u2022",
                accent=REFINE,
            ),
            Line(
                "Dry Run first: validates and decodes every file and "
                "reports RMS and duration - writes nothing.",
                size=14,
                space_after=9,
                marker="\u2022",
                accent=REFINE,
            ),
            Line(
                "Completion registry: already-processed files are tracked "
                "and skipped on re-runs, so it is safe to re-launch over a "
                "partially processed folder.",
                size=14,
                space_after=9,
                marker="\u2022",
                accent=REFINE,
            ),
            Line(
                "Reads every shared suite format - output stays in "
                "the source container where the suite can encode it.",
                size=14,
                space_after=9,
                marker="\u2022",
                accent=REFINE,
            ),
            Line(
                "Best Audio measures each file and lets the ticked stages "
                "choose their own parameters - the run report and "
                "refinery_decisions.csv name every decision.",
                size=14,
                space_after=9,
                marker="\u2022",
                accent=REFINE,
            ),
            Line(
                "FFmpeg on PATH is required to decode and export audio and "
                "for the Normalise stage; pedalboard hosts the Plugins chain.",
                size=14,
                space_after=9,
                marker="\u2022",
                accent=REFINE,
            ),
        ],
    )
    add_footer(slide, number)


def slide_pipeline_steps(prs: Presentation, number: int) -> None:
    """Build the per-file pipeline walkthrough table."""
    slide = new_slide(prs)
    add_title(
        slide,
        "Inside the Pipeline - What Happens to Each File",
        accent=REFINE,
    )
    add_table(
        slide,
        0.55,
        1.3,
        12.2,
        5.55,
        PIPELINE_HEADERS,
        PIPELINE_ROWS,
        [3.0, 9.2],
        font_size=12,
        accent=REFINE,
    )
    add_footer(slide, number)


def slide_enrich_order(prs: Presentation, number: int) -> None:
    """Build the ENRICH eleven-module run-order table."""
    slide = new_slide(prs)
    add_title(
        slide,
        "ENRICH: Eleven Modules, One Fixed Order",
        "Run the modules in this order for complete, correct results",
        ENRICH,
    )
    add_table(
        slide,
        0.55,
        1.35,
        12.2,
        5.4,
        ENRICH_HEADERS,
        ENRICH_ROWS,
        [0.6, 3.2, 8.4],
        font_size=11,
        accent=ENRICH,
        center_cols=(0,),
    )
    add_footer(slide, number)


def slide_analysers(prs: Presentation, number: int) -> None:
    """Build the four independent analyser cards."""
    slide = new_slide(prs)
    add_title(
        slide,
        "The Analysers: BPM, Key, ReplayGain & Fingerprinting",
        accent=ENRICH,
    )
    add_card(
        slide,
        0.55,
        1.3,
        6.0,
        2.45,
        "BPM Analyzer",
        [
            Line(
                "Tempo via librosa audio analysis, with half-time/"
                "double-time guarding.",
                lead="Detects:",
            ),
            Line(
                "TBPM (MP3/WAV/AIFF), Vorbis comment (FLAC/OGG/Opus), tmpo atom (M4A).",
                lead="Writes:",
            ),
        ],
        ENRICH,
        ENRICH_LIGHT,
        title_size=15,
        body_size=12,
    )
    add_card(
        slide,
        6.75,
        1.3,
        6.0,
        2.45,
        "Key Detector",
        [
            Line(
                "Musical key via chromagram analysis and template matching (24 keys).",
                lead="Detects:",
            ),
            Line(
                "TKEY (MP3/WAV/AIFF), initialkey Vorbis comment (FLAC/OGG/Opus), "
                "initialkey iTunes atom (M4A/MP4).",
                lead="Writes:",
            ),
        ],
        ENRICH,
        ENRICH_LIGHT,
        title_size=15,
        body_size=12,
    )
    add_card(
        slide,
        0.55,
        3.95,
        6.0,
        2.45,
        "ReplayGain Analyzer",
        [
            Line(
                "Perceived loudness via FFmpeg's ebur128 filter (ITU-R BS.1770).",
                lead="Measures:",
            ),
            Line(
                "ReplayGain v2 tags, or Opus R128 gain tags in Auto mode.",
                lead="Writes:",
            ),
            Line(
                "Tag format Auto, ReplayGain or R128; peaks stay ReplayGain.",
                marker="\u2022",
            ),
            Line(
                "Metadata-only and reversible by deleting tags.",
                marker="\u2022",
            ),
        ],
        ENRICH,
        ENRICH_LIGHT,
        title_size=15,
        body_size=12,
    )
    add_card(
        slide,
        6.75,
        3.95,
        6.0,
        2.45,
        "Audio Fingerprinter",
        [
            Line(
                "Chromaprint fingerprints via the external fpcalc utility.",
                lead="Creates:",
            ),
            Line(
                "Unknown tracks identified through the AcoustID database.",
                lead="Matches:",
            ),
            Line(
                "AcoustID metadata written to matched files on request.",
                lead="Tags:",
            ),
        ],
        ENRICH,
        ENRICH_LIGHT,
        title_size=15,
        body_size=12,
    )
    add_footer(slide, number)


def slide_tag_chain(prs: Presentation, number: int) -> None:
    """Build the BPM-to-Tempo tag-chain slide."""
    slide = new_slide(prs)
    add_title(
        slide,
        "The Tag Chain: BPM to Tempo",
        "Tempo Analyzer transforms each format's native BPM tag into a marking",
        ENRICH,
    )
    add_flow(
        slide,
        0.55,
        1.45,
        6.0,
        0.8,
        ["BPM Analyzer", "Tempo Analyzer"],
        ENRICH,
    )
    add_textbox(
        slide,
        6.85,
        1.45,
        5.9,
        0.8,
        [
            Line(
                "Tempo Analyzer must run after BPM Analyzer - it reads the "
                "BPM tag that BPM writes.",
                size=12,
                italic=True,
                color=GREY_TEXT,
                space_after=0,
            )
        ],
    )
    add_card(
        slide,
        0.55,
        2.6,
        12.2,
        2.65,
        "Tempo Analyzer",
        [
            Line(
                "Reads the BPM tag (written by BPM Analyzer) and converts the "
                "number into a human-readable marking - Allegro, House, "
                "Fast Run, and more",
                marker="\u2022",
            ),
            Line(
                "Seven selectable naming schemes - the marking lands in each "
                "format's native tag:",
                marker="\u2022",
            ),
            Line(
                "TXXX:TEMPO (ID3) - MP3",
                marker="-",
            ),
            Line(
                "tempo (Vorbis comment) - FLAC, OGG, Opus",
                marker="-",
            ),
            Line(
                "----:com.apple.iTunes:TEMPO (freeform) - M4A, MP4",
                marker="-",
            ),
            Line(
                "It will not detect BPM itself - if the BPM tag is missing, "
                "there is nothing to convert",
                marker="\u2022",
            ),
        ],
        ENRICH,
        ENRICH_LIGHT,
        title_size=15,
        body_size=12,
    )
    add_card(
        slide,
        0.55,
        5.4,
        12.2,
        1.35,
        "Tag transformers, not analysers",
        [
            Line(
                "Tempo Analyzer performs no audio analysis of its own - it "
                "consumes what another tool wrote. Key Detector writes TKEY "
                "independently, and mood tagging works straight from the "
                "audio signal.",
            )
        ],
        NAVY,
        CARD_GREY,
        title_size=13,
        body_size=12,
    )
    add_footer(slide, number)


def slide_mood_chain(prs: Presentation, number: int) -> None:
    """Build the signal-based mood tagging slide."""
    slide = new_slide(prs)
    add_title(
        slide,
        "The Mood Chain: Signal-Based Mood Tagging",
        "Mood is estimated from the audio itself, not from other tags",
        ENRICH,
    )
    add_card(
        slide,
        0.55,
        1.35,
        6.0,
        3.85,
        "Mood Analyzer",
        [
            Line(
                "Estimates mood directly from the audio signal - no "
                "pre-existing tags needed",
                marker="\u2022",
            ),
            Line(
                "Derives arousal and valence features and maps them to "
                "three mood words",
                marker="\u2022",
            ),
            Line(
                "Can write mood, confidence, and energy metadata",
                marker="\u2022",
            ),
            Line(
                "Include subfolders scans a whole library tree in one run",
                marker="\u2022",
            ),
        ],
        ENRICH,
        ENRICH_LIGHT,
        title_size=15,
        body_size=12,
    )
    add_card(
        slide,
        0.55,
        5.45,
        12.2,
        1.3,
        "Formats",
        [
            Line(
                "Mood Analyzer supports all shared suite formats: MP3, FLAC, "
                "OGG, M4A, MP4, Opus, WAV, and AIFF variants.",
            )
        ],
        NAVY,
        CARD_GREY,
        title_size=13,
        body_size=12,
    )
    add_footer(slide, number)


def slide_genre_chain(prs: Presentation, number: int) -> None:
    """Build the genre-chain slide."""
    slide = new_slide(prs)
    add_title(
        slide,
        "The Genre Chain: Track to Standard Field",
        "Move curated genres into the field every player reads",
        ENRICH,
    )
    add_card(
        slide,
        0.55,
        1.3,
        6.0,
        5.3,
        "Album Genre Tagger",
        [
            Line(
                "Reads TITLEGENRE from every track in a folder, "
                "format-aware (TXXX / Vorbis / MP4 freeform)",
                marker="\u2022",
            ),
            Line(
                "De-duplicates and sorts, then writes a consolidated "
                "ALBUMGENRE (plus an ALBUMDERIVED flag)",
                marker="\u2022",
            ),
            Line(
                "Requires a minimum coverage - default 50% of tracks - "
                "before it will act",
                marker="\u2022",
            ),
        ],
        ENRICH,
        ENRICH_LIGHT,
        title_size=15,
        body_size=13,
    )
    add_card(
        slide,
        6.75,
        1.3,
        6.0,
        5.3,
        "Genre Sync",
        [
            Line(
                "Populates the standard Genre field (TCON on ID3) using a "
                "priority system across title, artist, and album-level "
                "custom genre fields",
                marker="\u2022",
            ),
            Line(
                "Special handling for Various Artists compilations",
                marker="\u2022",
            ),
            Line(
                "Makes your curated taxonomy visible to players that only read "
                "the standard genre tag",
                marker="\u2022",
            ),
            Line(
                "Every taggable suite format - MP3, FLAC, OGG, M4A, "
                "MP4, Opus, WAV, AIFF/AIF, WavPack, APE, Musepack, "
                "Speex, DSF, WMA",
                marker="\u2022",
            ),
        ],
        ENRICH,
        ENRICH_LIGHT,
        title_size=15,
        body_size=13,
    )
    add_footer(slide, number)


def slide_cleaning(prs: Presentation, number: int) -> None:
    """Build the cleaning, artwork, and lyrics slide."""
    slide = new_slide(prs)
    add_title(
        slide,
        "Cleaning, Artwork, Lyrics & Identification",
        accent=ENRICH,
    )
    add_card(
        slide,
        0.55,
        1.3,
        3.9,
        5.3,
        "Metadata Scrubber",
        [
            Line(
                "Cleans tag clutter across all supported formats "
                "(except AAC) while always preserving Artist, "
                "Album, and Title",
                marker="\u2022",
            ),
            Line(
                "Selectively keep custom tags - lyrics, ratings - via an "
                "interactive checkbox interface",
                marker="\u2022",
            ),
            Line(
                "Selections persist between runs",
                marker="\u2022",
            ),
            Line(
                "Runs first in the ENRICH sequence",
                marker="\u2022",
            ),
        ],
        ENRICH,
        ENRICH_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_card(
        slide,
        4.7,
        1.3,
        3.9,
        5.3,
        "Album Art Synchronizer",
        [
            Line(
                "Looks up artwork via MusicBrainz against Fanart.tv, "
                "Deezer, and iTunes Store",
                marker="\u2022",
            ),
            Line(
                "Prefers the Album Artist tag for accuracy on compilations",
                marker="\u2022",
            ),
            Line(
                "Embeds artwork into file tags and writes a folder.jpg",
                marker="\u2022",
            ),
            Line(
                "Runs after the tag rewrites and before Lyrics Manager",
                marker="\u2022",
            ),
        ],
        ENRICH,
        ENRICH_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_card(
        slide,
        8.85,
        1.3,
        3.9,
        5.3,
        "Lyrics Manager",
        [
            Line(
                "Fetches synced (timestamped) or plain lyrics from the "
                "LRCLIB online source",
                marker="\u2022",
            ),
            Line(
                "Embeds lyrics straight into each file's tags, so they "
                "travel with the file",
                marker="\u2022",
            ),
            Line(
                "Files are matched by artist and title tags; missing or "
                "Unknown tags are skipped",
                marker="\u2022",
            ),
        ],
        ENRICH,
        ENRICH_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_footer(slide, number)


def slide_conversion(prs: Presentation, number: int) -> None:
    """Build the conversion, ripping, and extraction slide."""
    slide = new_slide(prs)
    add_title(
        slide,
        "Conversion, Ripping & Extraction",
        accent=UTIL,
    )
    add_card(
        slide,
        0.55,
        1.25,
        3.9,
        5.4,
        "Music Format Converter",
        [
            Line(
                "Batch conversion across 14 formats: MP3, AAC, M4A, OGG, "
                "Opus, WMA, MP4, FLAC, WAV, ALAC, AIFF, AIF, WavPack, Speex",
                marker="\u2022",
            ),
            Line(
                "Explicit bitrate and VBR/CBR where the codec supports both; "
                "SoXR or SWR resampler",
                marker="\u2022",
            ),
            Line(
                "Stream copy remux, cover art where the target allows it, tags, "
                "and Replace, Skip or Rename overwrite rules",
                marker="\u2022",
            ),
            Line(
                "Actively prevents invalid conversions: same-format "
                "re-encodes and lossy to lossless",
                marker="\u2022",
            ),
            Line(
                "Only valid output formats for the detected input are shown",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_card(
        slide,
        4.7,
        1.25,
        3.9,
        5.4,
        "CD Ripper",
        [
            Line(
                "Rips physical audio CDs to FLAC, MP3, OGG, M4A, WAV, or Opus",
                marker="\u2022",
            ),
            Line(
                "MusicBrainz lookup with inline metadata correction before encoding",
                marker="\u2022",
            ),
            Line(
                "Windows-only; requires Administrator rights",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_card(
        slide,
        8.85,
        1.25,
        3.9,
        5.4,
        "ASX Playlist Extractor",
        [
            Line(
                "Reads XML-based .asx playlist files, which point to "
                "audio elsewhere on disk",
                marker="\u2022",
            ),
            Line(
                "Copies the referenced files into a target directory",
                marker="\u2022",
            ),
            Line(
                "Fallback format detection across every supported "
                "audio extension if the referenced file is not at "
                "the exact path",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_footer(slide, number)


def slide_maintenance(prs: Presentation, number: int) -> None:
    """Build the library maintenance and safety-nets slide."""
    slide = new_slide(prs)
    add_title(
        slide,
        "Library Maintenance & Organisation",
        accent=UTIL,
    )
    add_card(
        slide,
        0.55,
        1.25,
        6.0,
        2.55,
        "Library Statistics Dashboard",
        [
            Line(
                "Scans a library and aggregates metadata already present "
                "in tags - read-only, no analysis and no tag writes",
                marker="\u2022",
            ),
            Line(
                "Summary counts, charts, missing-data lists, completeness, and "
                "CSV, JSON, M3U, HTML and Rekordbox XML exports",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_card(
        slide,
        6.75,
        1.25,
        6.0,
        2.55,
        "Tag-Based File Reorganizer",
        [
            Line(
                "Moves/copies files into a user-defined tag-based folder hierarchy",
                marker="\u2022",
            ),
            Line(
                "Separate templates for named album artists and Various "
                "Artists releases - preview-first, Dry Run on by default",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_card(
        slide,
        0.55,
        4.0,
        6.0,
        2.55,
        "Album Art Normalizer",
        [
            Line(
                "Standardises embedded artwork across every supported suite format",
                marker="\u2022",
            ),
            Line(
                "Center-crops, resizes to a square resolution, re-encodes "
                "as an optimised JPEG; also normalises folder.jpg to "
                "1000 x 1000",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_card(
        slide,
        6.75,
        4.0,
        6.0,
        2.55,
        "Tag Field Updater",
        [
            Line(
                "Rewrites separator characters (slash to semicolon) in the "
                "genre tag fields across the library",
                marker="\u2022",
            ),
            Line(
                "Also fills tags from filenames with ordered patterns such "
                "as %artist% - %title%",
                marker="\u2022",
            ),
            Line(
                "Runs on UTIL, not in the ENRICH sequence - Dry Run previews "
                "every change",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_footer(slide, number)


def slide_repair_pitch(prs: Presentation, number: int) -> None:
    """Build the restoration, channel, pitch and duplicate cards."""
    slide = new_slide(prs)
    add_title(
        slide,
        "Repair, Channels, Pitch & Duplicates",
        accent=UTIL,
    )
    add_card(
        slide,
        0.55,
        1.25,
        6.0,
        2.55,
        "Restoration (Declip)",
        [
            Line(
                "Rebuilds flat-topped peaks lost to clipping, measured against "
                "the file's own peak; a clean file is left exactly as it is",
                marker="\u2022",
            ),
            Line(
                "Four modes - declip, decrackle, wowflutter and dereverb - run "
                "alone or as an ordered stage chain in one undoable step",
                marker="\u2022",
            ),
            Line(
                "Diagnose measures each file and recommends stages; the "
                "ordered Stages list and --stages keep the order",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_card(
        slide,
        6.75,
        1.25,
        6.0,
        2.55,
        "Channel Tools",
        [
            Line(
                "Applies one channel rule in place: mono, dual mono, phase "
                "invert, mid/side encode or decode, stereo width (0-400%) or "
                "a 5.0/5.1 ITU-R BS.775 surround downmix",
                marker="\u2022",
            ),
            Line(
                "Keeps tags, sample rate and bit depth; a rule that changes "
                "nothing writes nothing (audiosuite channels)",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_card(
        slide,
        0.55,
        4.0,
        6.0,
        2.55,
        "Pitch / Time",
        [
            Line(
                "Tempo mode changes length and keeps pitch; Pitch mode changes "
                "pitch and keeps length",
                marker="\u2022",
            ),
            Line(
                "Writes each result as a new file beside its source and never "
                "modifies the original (audiosuite pitchtime)",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_card(
        slide,
        6.75,
        4.0,
        6.0,
        2.55,
        "Duplicate Finder",
        [
            Line(
                "Finds the same recording by Chromaprint fingerprint or by "
                "exact hash, and groups copies with different encodings",
                marker="\u2022",
            ),
            Line(
                "Extras go to quarantine, the Recycle Bin, or become an ASX "
                "stub the ASX Playlist Extractor can restore; always recursive "
                "(audiosuite duplicates)",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_footer(slide, number)


def slide_extraction(prs: Presentation, number: int) -> None:
    """Build the artwork, cue, join and split cards."""
    slide = new_slide(prs)
    add_title(
        slide,
        "Extraction, Cue Sheets, Joining & Splitting",
        accent=UTIL,
    )
    add_card(
        slide,
        0.55,
        1.25,
        6.0,
        2.55,
        "Artwork Extractor",
        [
            Line(
                "Writes each file's embedded cover beside it as cover.jpg or "
                "cover.png - no tag is rewritten and no audio byte changes",
                marker="\u2022",
            ),
            Line(
                "Keeps existing sidecars unless Replace an existing sidecar is "
                "ticked; Include subfolders walks a tree (audiosuite artwork "
                "extract)",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_card(
        slide,
        6.75,
        1.25,
        6.0,
        2.55,
        "CUE Sheet Generator",
        [
            Line(
                "Writes one .cue sheet for a folder of track files - "
                "album.cue by default - one FILE block per track with its "
                "number, title and performer",
                marker="\u2022",
            ),
            Line(
                "Reads the folder one level deep - each folder is its own "
                "album (audiosuite cue generate)",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_card(
        slide,
        0.55,
        4.0,
        6.0,
        2.55,
        "Audio Joiner",
        [
            Line(
                "Joins a folder's recordings end to end in the order you set, "
                "with silence gaps or equal-power crossfades at the boundaries",
                marker="\u2022",
            ),
            Line(
                "Stream-copies when segments share codec and parameters; "
                "mismatched segments are re-encoded and the report says so "
                "(audiosuite join)",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_card(
        slide,
        6.75,
        4.0,
        6.0,
        2.55,
        "Track Splitter",
        [
            Line(
                "Cuts each recording into tracks at its silent gaps, written "
                "at the source's own depth into a split folder",
                marker="\u2022",
            ),
            Line(
                "Numbered names, a boundary rule and an optional CUE sheet; "
                "the source is never modified (audiosuite split)",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    add_footer(slide, number)


def slide_undo_tab(prs: Presentation, number: int) -> None:
    """Build the UNDO tab and Undo Tag Edits slide."""
    slide = new_slide(prs)
    add_title(
        slide,
        "The UNDO Tab: Undo Tag Edits",
        "Undo Tag Edits sits on its own tab now - it is not a UTIL card and "
        "not a batch step",
        NAVY,
    )
    add_card(
        slide,
        0.55,
        1.35,
        6.0,
        5.35,
        "Undo Tag Edits",
        [
            Line(
                "The UNDO tab holds the Undo Tag Edits card and its Open Undo "
                "button, which starts the standalone undo window on demand",
                marker="\u2022",
            ),
            Line(
                "Saved runs are listed newest first: pick one, read the "
                "preview, click Undo Selected Run and confirm",
                marker="\u2022",
            ),
            Line(
                "Undo restores tag edits, in-place audio writes byte for byte, "
                "moved files, copies made and files deleted by a saved run",
                marker="\u2022",
            ),
            Line(
                "The 50 most recent runs are kept; dry runs and runs that "
                "changed nothing are not recorded",
                marker="\u2022",
            ),
        ],
        NAVY,
        CARD_GREY,
        title_size=16,
        body_size=13,
    )
    add_card(
        slide,
        6.75,
        1.35,
        6.0,
        5.35,
        "Why it has its own tab",
        [
            Line(
                "Undo Tag Edits is a utility tool, but the driver leaves it "
                "out of the UTIL grid and shows it on the UNDO tab instead",
                marker="\u2022",
            ),
            Line(
                "The UNDO tab carries no folder bar, Mode, SELECT ALL, "
                "Auto Start, Auto End, Clear Logs or Parallel controls, and "
                "its card has no checkbox",
                marker="\u2022",
            ),
            Line(
                "Opening Undo does not start or change a batch",
                marker="\u2022",
            ),
            Line(
                "Also available from Undo_Tag_Edits.pyw or python "
                "utilities/undo.py (list, show, undo)",
                marker="\u2022",
            ),
        ],
        NAVY,
        CARD_GREY,
        title_size=16,
        body_size=13,
    )
    add_footer(slide, number)


def slide_model_tools(prs: Presentation, number: int) -> None:
    """Build the Stem Separator's card."""
    slide = new_slide(prs)
    add_title(
        slide,
        "Model-Based Tools: Separation",
        "It runs a trained model, fetched on first use",
        UTIL,
    )
    add_card(
        slide,
        0.55,
        1.35,
        6.0,
        5.35,
        "Stem Separator",
        [
            Line(
                "Splits a mixed track into vocals, drums, bass and other - or "
                "guitar and piano with htdemucs_6s - using Demucs, an "
                "open-source source-separation model",
                marker="\u2022",
            ),
            Line(
                "Writes each stem as its own file into an output folder - the "
                "source is never modified, so there is nothing to undo",
                marker="\u2022",
            ),
            Line(
                "Three models, two-stem mode (vocals plus instrumental), WAV or "
                "FLAC at 16 or 24 bits, a selectable stem list, and an optional "
                "mix of the parts you exported",
                marker="\u2022",
            ),
            Line(
                "Runs on CPU or CUDA; the 80 MB model downloads once and is "
                "cached (audiosuite stems)",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=16,
        body_size=13,
    )
    add_footer(slide, number)


def slide_inspect_edit(prs: Presentation, number: int) -> None:
    """Build the Spectral Viewer and Tag Editor cards."""
    slide = new_slide(prs)
    add_title(
        slide,
        "Working on a Single File: Looking & Editing",
        "The batches run themselves - these two put one file in front of you",
        UTIL,
    )
    add_card(
        slide,
        0.55,
        1.35,
        6.0,
        5.35,
        "Spectral Viewer",
        [
            Line(
                "Draws an FFT spectrogram: time left to right, frequency "
                "bottom to top, colour is loudness in dB relative to the peak",
                marker="\u2022",
            ),
            Line(
                "An inspection tool - it never retags, re-encodes or moves "
                "audio, and the only files it writes are the PNGs you export",
                marker="\u2022",
            ),
            Line(
                "Adjust the export folder, time window, frequency ceiling, "
                "colour range, FFT size and colour map, then zoom and pan "
                "before exporting",
                marker="\u2022",
            ),
            Line(
                "Headless: audiosuite spectrogram renders a folder, one PNG per file",
                marker="\u2022",
            ),
            Line(
                "Its counterpart Spectral Repair edits the region you select and "
                "writes the audio back, reporting what moved and what did not",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=16,
        body_size=13,
    )
    add_card(
        slide,
        6.75,
        1.35,
        6.0,
        5.35,
        "Tag Editor",
        [
            Line(
                "An interactive grid over the common tag fields plus custom "
                "fields, multi-value lists, lyrics and artwork; a quick read "
                "fills it in place inside Setup when a folder has files",
                marker="\u2022",
            ),
            Line(
                "Every tag-changing action is a tick box; EXECUTE TAG REQUESTS "
                "runs the ticked single-field, bulk, Copy fields, template, "
                "CSV and Lookup requests together",
                marker="\u2022",
            ),
            Line(
                "Every live write is recorded as one undoable batch, "
                "restorable from Undo Tag Edits",
                marker="\u2022",
            ),
            Line(
                "Headless: audiosuite tag-edit writes one field, or imports a "
                "CSV of per-file edits",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=16,
        body_size=13,
    )
    add_footer(slide, number)


def slide_waveform_spectral(prs: Presentation, number: int) -> None:
    """Build the Waveform Editor and Spectral Repair slide."""
    slide = new_slide(prs)
    add_title(
        slide,
        "Waveform & Spectral Editing",
        "Hands-on editing of the audio itself",
        UTIL,
    )
    add_card(
        slide,
        0.55,
        1.35,
        6.0,
        5.35,
        "Waveform Editor",
        [
            Line(
                "Edits one recording's samples on a waveform canvas: crop, "
                "delete, copy, paste, fades, gain and peak normalise",
                marker="\u2022",
            ),
            Line(
                "Reads every suite format and writes WAV or FLAC - Save As "
                "writes a copy, Save over original replaces a WAV or FLAC "
                "source",
                marker="\u2022",
            ),
            Line(
                "Up to 50 undo steps, an A/B preview of original and edited "
                "audio, and an edit script such as crop:0-60,gain:-3",
                marker="\u2022",
            ),
            Line(
                "Headless: audiosuite waveform - the UTIL card opens the window "
                "with the saved script prefilled",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=16,
        body_size=13,
    )
    add_card(
        slide,
        6.75,
        1.35,
        6.0,
        5.35,
        "Spectral Repair",
        [
            Line(
                "Draws a spectrogram and repairs one or more time/frequency "
                "regions: Attenuate a hum, or Heal with interpolate, spectral "
                "or harmonic",
                marker="\u2022",
            ),
            Line(
                "Keeps an ordered Regions list, applies one or all regions, and "
                "loops Play Before and Play After previews without writing",
                marker="\u2022",
            ),
            Line(
                "Writes the repaired audio back over the file, keeping its "
                "sample rate, bit depth and tags; each save is one undoable "
                "step",
                marker="\u2022",
            ),
            Line(
                "Unlike Spectral Viewer it rewrites audio; headless audiosuite "
                "spectral repeats one saved selection across a folder",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=16,
        body_size=13,
    )
    add_footer(slide, number)


def slide_formats(prs: Presentation, number: int) -> None:
    """Build the format-support matrix slide."""
    slide = new_slide(prs)
    add_title(
        slide,
        "Format Support at a Glance",
        "Source-and-output support per tool (see each tool's own guide)",
    )
    add_table(
        slide,
        0.4,
        1.2,
        12.5,
        5.8,
        FORMAT_HEADERS,
        FORMAT_ROWS,
        [3.0, 0.85, 0.85, 0.85, 0.85, 0.85, 5.25],
        font_size=8,
        accent=NAVY,
        center_cols=(1, 2, 3, 4, 5),
    )
    add_footer(slide, number)


def slide_chooser(prs: Presentation, number: int) -> None:
    """Build the task-to-tool chooser table."""
    slide = new_slide(prs)
    add_title(
        slide,
        "Choosing the Right Tool for a Task",
    )
    add_table(
        slide,
        0.55,
        1.25,
        12.2,
        5.6,
        CHOOSER_HEADERS,
        CHOOSER_ROWS,
        [5.2, 7.0],
        font_size=11,
        accent=ENRICH,
    )
    add_footer(slide, number)


def slide_getting_started(prs: Presentation, number: int) -> None:
    """Build the getting-started slide."""
    slide = new_slide(prs)
    add_title(
        slide,
        "Getting Started",
        "Three ways to run the suite",
    )
    add_card(
        slide,
        0.55,
        1.3,
        3.9,
        3.8,
        "1 - Master Driver",
        [
            Line(
                "Launch Master_Driver.pyw",
                marker="\u2022",
            ),
            Line(
                "Pick a tab, point it at a music folder, tick the tools you want",
                marker="\u2022",
            ),
            Line(
                "Click LAUNCH REFINERY, LAUNCH ENRICH PROCESS or LAUNCH UTILITY "
                "PROCESS - Auto-Start/Auto-End make it hands-off",
                marker="\u2022",
            ),
            Line(
                "Use the UNDO tab to open Undo Tag Edits and restore a saved run",
                marker="\u2022",
            ),
            Line(
                "Recommended for your first full-library run",
                marker="\u2022",
            ),
        ],
        NAVY,
        CARD_GREY,
        title_size=15,
        body_size=12,
    )
    add_card(
        slide,
        4.7,
        1.3,
        3.9,
        3.8,
        "2 - Individual tools",
        [
            Line(
                "Every tool has its own launcher - Audio_Refinery.pyw, "
                "BPM_Analyzer.pyw, Library_Stats.pyw, and 30 more",
                marker="\u2022",
            ),
            Line(
                "Double-click to open just that tool",
                marker="\u2022",
            ),
            Line(
                "Best for focused, single-album work",
                marker="\u2022",
            ),
        ],
        ENRICH,
        ENRICH_LIGHT,
        title_size=15,
        body_size=12,
    )
    add_card(
        slide,
        8.85,
        1.3,
        3.9,
        3.8,
        "3 - Command line",
        [
            Line(
                r"audiosuite <command> <directory> [options]",
                marker="\u2022",
            ),
            Line(
                r'Example: audiosuite album-art "D:\Music\Beatles" --dry',
                marker="\u2022",
            ),
            Line(
                "Run audiosuite --help for the full command list",
                marker="\u2022",
            ),
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=15,
        body_size=12,
    )
    add_card(
        slide,
        0.55,
        5.4,
        12.2,
        1.5,
        "Tips for your first run",
        [
            Line(
                "Start with Dry Run wherever a tool offers it - you see "
                "exactly what would happen before anything is written",
                marker="\u2022",
            ),
            Line(
                "FFmpeg on PATH is needed for conversion, ReplayGain "
                "analysis, and loudness normalisation",
                marker="\u2022",
            ),
            Line(
                "Every tool's Help button opens its own User Guide",
                marker="\u2022",
            ),
        ],
        NAVY,
        CARD_GREY,
        title_size=13,
        body_size=12,
    )
    add_footer(slide, number)


def slide_next_steps(prs: Presentation, number: int) -> None:
    """Build the where-to-go-next slide."""
    slide = new_slide(prs)
    add_title(
        slide,
        "Where to Go Next",
        "documentation/docs/index.md is the front door - guides, reference and the API",
    )
    add_textbox(
        slide,
        0.55,
        1.35,
        12.2,
        5.4,
        [
            Line(
                "Each tool's own User Guide - every setting, default "
                "value, and step-by-step walkthrough "
                "(documentation/user_guides/individual_programs/)",
                size=15,
                space_after=10,
                marker="\u2022",
            ),
            Line(
                f"The Suite Overview - how the {TOOL_COUNT} tools are grouped, and "
                "which one to reach for (documentation/docs/user/suite-overview.md)",
                size=15,
                space_after=10,
                marker="\u2022",
            ),
            Line(
                "The Logging System Guide - log file locations, formats, "
                "and troubleshooting by message",
                size=15,
                space_after=10,
                marker="\u2022",
            ),
            Line(
                "Retries, failure handling and cleanup - what happens when "
                "a file or a batch step fails (documentation/docs/resilience.md)",
                size=15,
                space_after=10,
                marker="\u2022",
            ),
            Line(
                "Security - API keys, credentials, and safe file handling "
                "(documentation/docs/user/security.md)",
                size=15,
                space_after=10,
                marker="\u2022",
            ),
            Line(
                "The CLI Commands Reference - every command and option "
                "(documentation/user_guides/reference/CLI_Commands_Reference.md)",
                size=15,
                space_after=10,
                marker="\u2022",
            ),
        ],
    )
    add_footer(slide, number)


def slide_closing(prs: Presentation) -> None:
    """Build the closing slide."""
    slide = new_slide(prs)
    bg = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), SLIDE_W, SLIDE_H
    )
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()
    bg.shadow.inherit = False
    centered = PP_ALIGN.CENTER
    add_textbox(
        slide,
        0.9,
        2.6,
        11.53,
        1.2,
        [
            Line(
                "Your library, refined.",
                size=44,
                bold=True,
                color=WHITE,
                align=centered,
                space_after=0,
            )
        ],
    )
    add_textbox(
        slide,
        0.9,
        3.85,
        11.53,
        0.6,
        [
            Line(
                "Repair it. Tag it. Convert it. Maintain it.",
                size=19,
                color=LIGHT_BLUE,
                align=centered,
                space_after=0,
            )
        ],
    )
    add_textbox(
        slide,
        0.9,
        4.55,
        11.53,
        0.5,
        [
            Line(
                "Launch Master_Driver.pyw to get started.",
                size=14,
                color=WHITE,
                align=centered,
                space_after=0,
            )
        ],
    )


def build_deck() -> Presentation:
    """Build the complete presentation and return it."""
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    slide_title(prs)
    slide_what(prs, 2)
    slide_map(prs, 3)
    slide_master_driver(prs, 4)
    add_divider(
        prs,
        "Stage 1",
        "REFINE - Audio Repair & Processing",
        "Fix the audio itself - declick, trim silence, enhance tone, "
        "normalise loudness - before anything is tagged.",
        REFINE,
    )
    slide_refinery(prs, 5)
    slide_pipeline_steps(prs, 6)
    add_divider(
        prs,
        "Stage 2",
        "ENRICH - Analysis & Tagging",
        "Analyse and tag - BPM, tempo, key, mood, genre, artwork, lyrics.",
        ENRICH,
    )
    slide_enrich_order(prs, 7)
    slide_analysers(prs, 8)
    slide_tag_chain(prs, 9)
    slide_mood_chain(prs, 10)
    slide_genre_chain(prs, 11)
    slide_cleaning(prs, 12)
    add_divider(
        prs,
        "Stage 3",
        "UTIL - Editing, Repair, Conversion & Maintenance",
        "Convert, extract, edit, repair and maintain - day-to-day library upkeep.",
        UTIL,
    )
    slide_model_tools(prs, 13)
    slide_inspect_edit(prs, 14)
    slide_waveform_spectral(prs, 15)
    slide_repair_pitch(prs, 16)
    slide_conversion(prs, 17)
    slide_extraction(prs, 18)
    slide_maintenance(prs, 19)
    slide_undo_tab(prs, 20)
    slide_formats(prs, 21)
    slide_chooser(prs, 22)
    slide_getting_started(prs, 23)
    slide_next_steps(prs, 24)
    slide_closing(prs)
    return prs


def main() -> None:
    """Generate the presentation file."""
    prs = build_deck()
    prs.save(OUTPUT)
    print(f"[DONE] wrote {OUTPUT} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
