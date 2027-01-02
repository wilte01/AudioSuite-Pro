"""Generate the sale buyer presentation from code.

The buyer deck is a sales artefact in ``sale/``.  Use this script so every
future change is made in code and rebuilt reproducibly, like the new-user
presentation under ``documentation/user_guides/suite_overview/``.

Usage (from anywhere, under the project .venv)::

    python utilities/generate_buyer_presentation.py
    python utilities/generate_buyer_presentation.py --output C:/temp/deck.pptx

Changed in 4.1.0: the coverage-floor card reads
[tool.coverage.report] fail_under directly from pyproject.toml.

Changed in 3.6.0: initial version - reproduces the 15-slide buyer deck in
code, including the Undo Tag Edits callouts and current layout.

Changed in 3.7.0: refreshes the measured figures for the WP-7 stage 2 tree
(58,935 Markdown lines, 16,248 collected tests, £270k - 788k replacement
range, 236k test lines on the cover).

Changed in 3.8.0: refreshes the measured figures for the D52 tree
(59,443 Markdown lines, 16,515 collected tests, £279k - 812k replacement
range, 242k test lines on the cover).

Changed in 3.8.0: refreshes the measured figures after the WP-10 cleanup
(59,573 Markdown lines, 16,600 collected tests, £280k - 817k replacement
range, 244k test lines on the cover) and the commit card (889 commits in
93 days).

Changed in 3.8.0: refreshes the measured figures after WP-11
(59,657 Markdown lines, 16,679 collected tests, 437,417 total Python lines,
£281k - 820k replacement range, 245k test lines on the cover) and keeps the
commit card (889 commits in 93 days).

Changed in 3.8.0: refreshes the measured figures after WP-12
(59,775 Markdown lines, 16,729 collected tests, 439,178 total Python lines,
£282k - 823k replacement range, 246k test lines on the cover) and the commit
card (890 commits in 93 days).

Changed in 3.8.0: refreshes the measured figures after the 4.0.0 release cut
(59,795 Markdown lines, 16,729 collected tests, 439,183 total Python lines,
£282k - 823k replacement range, 246k test lines on the cover) and the commit
card (893 commits in 93 days).

Changed in 4.1.0: refreshes the measured figures for the Channel Tools pilot,
Track Splitter, Tag-Based File Reorganizer and CD Ripper trees, keys the
repeated deck figures to constants and derives the commit count and day span
from git history.

Changed in 4.1.0: refreshes the measured figures after the Album Art Normalizer
and Music Format Converter parity waves (195,758 production lines, 251,448 test
lines, 447,206 total Python lines, 16,949 collected tests, 593 test modules,
61,852 Markdown lines, replacement range £287k - 839k, central ~447k) and keeps
the commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Audio Fingerprinter
parameter parity (W2-6) (196,332 production lines, 252,715 test lines, 449,047
total Python lines, 17,026 collected tests, 596 test modules, 61,920 Markdown
lines, replacement range £289k - 842k, central ~449k) and keeps the commit card
derived from git history.

Changed in 4.1.0: refreshes the measured figures after the Audio Fingerprinter
Max Length shared-preference fix (196,452 production lines, 252,917 test lines,
449,369 total Python lines, 17,040 collected tests, 596 test modules, 61,932
Markdown lines, replacement range £289k - 843k, central ~449k) and keeps the
commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after the parameter
consistency audit (197,426 production lines, 254,479 test lines, 451,905 total
Python lines, 17,121 collected tests, 597 test modules, 62,063 Markdown lines,
replacement range £291k - 847k, central ~452k) and keeps the commit card
derived from git history.

Changed in 4.1.0: refreshes the measured figures after Metadata Scrubber
parameter parity (W3-1) (197,757 production lines, 255,287 test lines, 453,044
total Python lines, 17,154 collected tests, 599 test modules, 62,118 Markdown
lines, replacement range £291k - 849k, central ~453k) and keeps the commit
card derived from git history.

Changed in 4.1.0: refreshes the measured figures after ReplayGain Analyzer
parameter parity (W3-2) (198,181 production lines, 256,374 test lines, 454,555
total Python lines, 17,206 collected tests, 601 test modules, 62,179 Markdown
lines, replacement range £292k - 852k, central ~455k) and keeps the commit
card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Album Genre Tagger
parameter parity (W3-3) (198,472 production lines, 257,218 test lines, 455,690
total Python lines, 17,246 collected tests, 603 test modules, 62,226 Markdown
lines, replacement range £293k - 854k, central ~456k) and keeps the commit
card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Album Art Sync
parameter parity (W3-4) (198,941 production lines, 258,459 test lines, 457,400
total Python lines, 17,286 collected tests, 606 test modules, 62,292 Markdown
lines, replacement range £294k - 858k, central ~457k) and keeps the commit
card derived from git history.

Changed in 4.1.0: refreshes the measured figures after BPM Analyzer
parameter parity (W3-5) (199,582 production lines, 259,599 test lines, 459,181
total Python lines, 17,323 collected tests, 608 test modules, 62,357 Markdown
lines, replacement range £295k - 861k, central ~459k) and keeps the commit
card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Key Detector
parameter parity (W3-6) (200,222 production lines, 260,576 test lines, 460,798
total Python lines, 17,366 collected tests, 610 test modules, 62,420 Markdown
lines, replacement range £296k - 864k, central ~461k) and keeps the commit
card derived from git history.

Changed in 4.1.0: refreshes the measured figures after the W3-6 audit and the
audit-after-each-step rule (200,255 production lines, 260,601 test lines,
460,856 total Python lines, 17,366 collected tests, 610 test modules, 62,430
Markdown lines, replacement range £296k - 864k, central ~461k) and keeps the
commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Mood Analyzer
parameter parity (W3-7) (200,617 production lines, 261,556 test lines, 462,173
total Python lines, 17,402 collected tests, 612 test modules, 62,492 Markdown
lines, replacement range £297k - 867k, central ~462k) and keeps the commit
card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Lyrics Manager
parameter parity (W3-8) and its audit (201,199 production lines, 263,031 test
lines, 464,230 total Python lines, 17,481 collected tests, 614 test modules,
62,576 Markdown lines, replacement range £298k - 870k, central ~464k) and keeps
the commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Tempo Analyzer
parameter parity (W3-9) (201,447 production lines, 263,740 test lines, 465,187
total Python lines, 17,523 collected tests, 615 test modules, 62,635 Markdown
lines, replacement range £299k - 872k, central ~465k) and keeps the commit card
derived from git history.

Changed in 4.1.0: refreshes the measured figures after Genre Sync parameter
parity (W3-10) (201,689 production lines, 264,415 test lines, 466,104 total
Python lines, 17,565 collected tests, 617 test modules, 62,684 Markdown lines,
replacement range £300k - 874k, central ~466k) and keeps the commit card
derived from git history.

Changed in 4.1.0: refreshes the measured figures after Restoration parameter
parity (W4-1) (202,455 production lines, 266,085 test lines, 468,540 total
Python lines, 17,656 collected tests, 619 test modules, 62,759 Markdown lines,
replacement range £301k - 879k, central ~469k) and keeps the commit card
derived from git history.

Changed in 4.1.0: refreshes the measured figures after Spectral Repair
parameter parity (W4-2) and its audit fixes (203,048 production lines,
267,490 test lines, 470,538 total Python lines, 17,715 collected tests,
622 test modules, 62,848 Markdown lines, replacement range £302k - 882k,
central ~471k) and keeps the commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Tag Field Updater
parameter parity (W4-3) (203,824 production lines, 268,969 test lines,
472,793 total Python lines, 17,770 collected tests, 624 test modules,
62,917 Markdown lines, replacement range £304k - 886k, central ~473k) and
keeps the commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after the Phase 4 code
review (203,822 production lines, 269,088 test lines, 472,910 total Python
lines, 17,776 collected tests, 624 test modules, 62,942 Markdown lines,
replacement range £304k - 887k, central ~473k) and keeps the commit card
derived from git history.

Changed in 4.1.0: refreshes the measured figures after Audio Joiner
parameter parity (W4-4) (204,588 production lines, 270,564 test lines,
475,152 total Python lines, 17,863 collected tests, 627 test modules,
63,010 Markdown lines, replacement range £305k - 891k, central ~475k) and
keeps the commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after the Audio Joiner
segment-editor polish (204,661 production lines, 270,696 test lines,
475,357 total Python lines, 17,867 collected tests, 627 test modules,
63,014 Markdown lines, replacement range £306k - 891k, central ~475k) and
keeps the commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Stem Separator
parameter parity (W4-5) (205,663 production lines, 272,508 test lines,
478,171 total Python lines, 17,916 collected tests, 630 test modules,
63,109 Markdown lines, replacement range £307k - 897k, central ~478k) and
keeps the commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after the W4-5 audit
fixes (205,590 production lines, 272,677 test lines, 478,267 total Python
lines, 17,923 collected tests, 630 test modules, 63,109 Markdown lines,
replacement range £307k - 897k, central ~478k) and keeps the commit card
derived from git history.

Changed in 4.1.0: refreshes the measured figures after Waveform Editor
parameter parity (W4-6) (206,253 production lines, 274,128 test lines,
480,381 total Python lines, 17,972 collected tests, 633 test modules,
63,217 Markdown lines, replacement range £309k - 901k, central ~480k) and
keeps the commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Spectral Viewer
parameter parity (W4-7) and its audit (206,965 production lines, 275,894 test
lines, 482,859 total Python lines, 18,070 collected tests, 636 test modules,
63,327 Markdown lines, replacement range £310k - 905k, central ~483k) and
keeps the commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Duplicate Finder
parameter parity (W4-8) (207,487 production lines, 277,460 test lines,
484,947 total Python lines, 18,160 collected tests, 639 test modules,
63,415 Markdown lines, replacement range £312k - 909k, central ~485k) and
keeps the commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Library Statistics
Dashboard parameter parity (W4-9) and its follow-up (207,935 production lines,
279,298 test lines, 487,233 total Python lines, 18,249 collected tests,
642 test modules, 63,519 Markdown lines, replacement range £313k - 914k,
central ~487k) and keeps the commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Artwork Extractor
parameter parity (W4-10) (208,309 production lines, 280,213 test lines,
488,522 total Python lines, 18,314 collected tests, 646 test modules,
63,619 Markdown lines, replacement range £314k - 916k, central ~489k) and
keeps the commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after CUE Sheet Generator
parameter parity (W4-11) (208,742 production lines, 281,260 test lines,
490,002 total Python lines, 18,368 collected tests, 650 test modules,
63,704 Markdown lines, replacement range £315k - 919k, central ~490k) and
keeps the commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after the CI floor fix
(208,750 production lines, 281,385 test lines, 490,135 total Python lines,
18,369 collected tests, 650 test modules, 63,732 Markdown lines, replacement
range £315k - 919k, central ~490k) and keeps the commit card derived from git
history.

Changed in 4.1.0: refreshes the measured figures after Pitch / Time parameter
parity (W4-12) (209,170 production lines, 282,434 test lines, 491,604 total
Python lines, 18,411 collected tests, 654 test modules, 63,805 Markdown
lines, replacement range £316k - 922k, central ~492k) and keeps the commit
card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Tag Editor card note and
parity entry (W4-13) (209,201 production lines, 282,543 test lines, 491,744
total Python lines, 18,416 collected tests, 654 test modules, 63,823 Markdown
lines, replacement range £316k - 922k, central ~492k) and keeps the commit
card derived from git history.

Changed in 4.1.0: refreshes the measured figures after ASX Playlist Extractor
parameter parity (W4-14) (209,423 production lines, 283,434 test lines,
492,857 total Python lines, 18,461 collected tests, 657 test modules, 63,861
Markdown lines, replacement range £317k - 924k, central ~493k) and keeps the
commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after Audio Refinery embedded
stage-mode parity (W5-1) (209,462 production lines, 283,713 test lines,
493,175 total Python lines, 18,466 collected tests, 657 test modules, 63,899
Markdown lines, replacement range £317k - 925k, central ~493k) and keeps the
commit card derived from git history.

Changed in 4.1.0: refreshes the measured figures after the Audio Refinery
standalone SELECT ALL and Clear Logs fix (209,596 production lines, 284,148
test lines, 493,744 total Python lines, 18,480 collected tests, 657 test
modules, 63,944 Markdown lines, replacement range £317k - 926k, central ~494k)
and keeps the commit card derived from git history.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any, cast

from pptx import Presentation as _new_presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.presentation import Presentation
from pptx.slide import Slide
from pptx.table import _Cell
from pptx.text.text import _Paragraph, _Run
from pptx.util import Inches, Pt

#: Repository root, used for the default output and live git queries.
REPO_ROOT = Path(__file__).resolve().parent.parent
#: Default output beside the rest of the sale pack.
DECK_PATH = REPO_ROOT / "sale" / "AudioSuite-Pro_Buyer_Presentation.pptx"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

#: Exact Markdown line count checked by the tests; slide 7 quotes the rounded
#: value below.
MARKDOWN_LINES_EXACT = "63,944"
#: Rounded Markdown line count quoted on slide 7.
MARKDOWN_LINES = "63,900"
#: Measured suite figures quoted in the deck; update with the sale pack.
PRODUCTION_K = "210k"
PRODUCTION_ROUND = "210,000"
TEST_K = "284k"
TEST_COUNT = "18,480"
TEST_MODULES = "657"
GUIDES = 36
PACKAGES = 40
LOCKED_PACKAGES = 170
PLAN_RECORDS = 50
AUDIT_RECORDS = 6
DECISION_RECORDS = PLAN_RECORDS + AUDIT_RECORDS
REPLACEMENT_RANGE = "£317k - 926k (central ~494k)"


def _git_output(*args: str) -> str:
    """Return one git query's standard output."""
    result = subprocess.run(
        ["git", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return result.stdout


def _head_commit_count() -> int:
    """Return git's commit count for HEAD."""
    return int(_git_output("rev-list", "--count", "HEAD").strip())


def _coverage_floor() -> int:
    """Return ``[tool.coverage.report] fail_under`` from pyproject.toml."""
    with (REPO_ROOT / "pyproject.toml").open("rb") as fh:
        pyproject: dict[str, Any] = tomllib.load(fh)
    return int(pyproject["tool"]["coverage"]["report"]["fail_under"])


def _commit_days() -> int:
    """Return the day span from the first commit to HEAD."""
    dates = _git_output("log", "--reverse", "--format=%cs", "HEAD").splitlines()
    if not dates:
        raise ValueError("git history is empty")
    return (date.fromisoformat(dates[-1]) - date.fromisoformat(dates[0])).days


def _rgb(value: int) -> RGBColor:
    """Build a colour from a hex value (python-pptx is untyped here)."""
    return RGBColor(  # type: ignore[no-untyped-call]
        (value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF
    )


NAVY = _rgb(0x1F3864)
INK = _rgb(0x2E2E2E)
GREY_TEXT = _rgb(0x5A5A5A)
WHITE = _rgb(0xFFFFFF)
LIGHT_BLUE = _rgb(0xBDD7EE)

REFINE = _rgb(0xC55A11)
ENRICH = _rgb(0x0F766E)
UTIL = _rgb(0x2E75B6)
GOLD = _rgb(0x8A6D1F)
RED = _rgb(0x9E2A2B)
REFINE_LIGHT = _rgb(0xFBEEE3)
ENRICH_LIGHT = _rgb(0xE2F1EF)
UTIL_LIGHT = _rgb(0xE7F0F9)
GOLD_LIGHT = _rgb(0xF8F4E6)
RED_LIGHT = _rgb(0xF7E8E8)
CARD_GREY = _rgb(0xF2F2F2)
ROW_ALT = _rgb(0xF7F7F7)

FONT = "Segoe UI"
MARKER = "\u2022"
FOOTER_TEXT = "AudioSuite-Pro  |  Confidential - prepared for prospective acquirers"


@dataclass(frozen=True)
class Line:
    """A single paragraph rendered inside a text box, card or table cell."""

    text: str
    size: float = 14
    bold: bool = False
    italic: bool = False
    color: RGBColor = INK
    space_after: float = 6
    marker: str = ""
    accent: RGBColor = NAVY
    align: PP_ALIGN = PP_ALIGN.LEFT


def _style(
    run: _Run,
    size: float,
    *,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor = INK,
) -> None:
    """Apply font styling to a run."""
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    run.font.name = FONT


def _render_paragraph(para: _Paragraph, line: Line) -> None:
    """Render one Line into a paragraph."""
    para.alignment = line.align
    para.space_after = Pt(line.space_after)
    if line.marker:
        run = para.add_run()
        run.text = line.marker + "  "
        _style(run, line.size, bold=True, color=line.accent)
    run = para.add_run()
    run.text = line.text
    _style(run, line.size, bold=line.bold, italic=line.italic, color=line.color)


def _new_slide(prs: Presentation) -> Slide:
    """Add a blank slide and return it."""
    return cast(Slide, prs.slides.add_slide(prs.slide_layouts[6]))


def _add_textbox(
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


def _add_title(slide: Slide, title: str, subtitle: str) -> None:
    """Add the navy accent bar, title and italic subtitle."""
    bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.3), Inches(0.44), Inches(0.09), Inches(0.5)
    )
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()
    bar.shadow.inherit = False
    _add_textbox(
        slide,
        0.55,
        0.38,
        12.4,
        1.0,
        [
            Line(title, size=27, bold=True, color=NAVY, space_after=2),
            Line(subtitle, size=13, italic=True, color=GREY_TEXT, space_after=0),
        ],
    )


def _add_footer(slide: Slide, number: int) -> None:
    """Add the confidentiality footer (left) and slide number (right)."""
    _add_textbox(
        slide,
        0.55,
        7.14,
        8.0,
        0.3,
        [Line(FOOTER_TEXT, size=9, color=GREY_TEXT, space_after=0)],
    )
    _add_textbox(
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


def _add_stat_card(
    slide: Slide,
    left: float,
    top: float,
    width: float,
    height: float,
    value: str,
    label: str,
    note: str,
    accent: RGBColor,
) -> None:
    """Add a white metric card with a coloured value, label and note."""
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = WHITE
    shape.line.color.rgb = accent
    shape.line.width = Pt(1.0)
    shape.shadow.inherit = False
    shape.adjustments[0] = 0.06
    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.12)
    tf.margin_right = Inches(0.1)
    tf.margin_top = Inches(0.05)
    tf.margin_bottom = Inches(0.05)
    for idx, (text, size, bold, color) in enumerate(
        (
            (value, 26, True, accent),
            (label, 10, True, INK),
            (note, 8, False, GREY_TEXT),
        )
    ):
        para = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        para.alignment = PP_ALIGN.CENTER
        para.space_after = Pt(0)
        run = para.add_run()
        run.text = text
        _style(run, size, bold=bold, color=color)


def _add_card(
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
    title_size: float = 15,
    body_size: float = 12,
) -> None:
    """Add a rounded card with a centred coloured title and body paragraphs."""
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
    title_para.alignment = PP_ALIGN.CENTER
    title_para.space_after = Pt(6)
    run = title_para.add_run()
    run.text = title
    _style(run, title_size, bold=True, color=accent)
    for line in body:
        para = tf.add_paragraph()
        _render_paragraph(para, replace(line, size=body_size, accent=accent))


def _bullets(*texts: str) -> list[Line]:
    """Build bullet Lines with the card's default spacing."""
    return [Line(text, marker=MARKER, space_after=6) for text in texts]


def _add_flow(
    slide: Slide,
    left: float,
    top: float,
    width: float,
    height: float,
    steps: tuple[str, ...],
    *,
    font_size: float,
) -> None:
    """Add a left-to-right navy pentagon/chevron flow."""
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
        shape.fill.fore_color.rgb = NAVY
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
        _style(run, font_size, bold=True, color=WHITE)


def _fill_cell(
    cell: _Cell,
    text: str,
    *,
    size: float,
    bold: bool = False,
    color: RGBColor = INK,
    fill: RGBColor,
    align: PP_ALIGN = PP_ALIGN.LEFT,
) -> None:
    """Write styled text into a table cell."""
    cell.fill.solid()  # type: ignore[no-untyped-call]
    cell.fill.fore_color.rgb = fill
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(0.07)
    cell.margin_right = Inches(0.06)
    cell.margin_top = Inches(0.03)
    cell.margin_bottom = Inches(0.03)
    tf = cell.text_frame
    tf.word_wrap = True
    para = tf.paragraphs[0]
    para.alignment = align
    run = para.add_run()
    run.text = text
    _style(run, size, bold=bold, color=color)


def _add_table(
    slide: Slide,
    left: float,
    top: float,
    width: float,
    height: float,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    *,
    font_size: float = 10.5,
    center_cols: tuple[int, ...] = (),
    row_heights: list[float] | None = None,
) -> None:
    """Add a navy-headed table with banded body rows."""
    count = len(rows) + 1
    gf = slide.shapes.add_table(
        count, len(headers), Inches(left), Inches(top), Inches(width), Inches(height)
    )
    table = gf.table
    table.first_row = False
    table.horz_banding = False
    for i, width_in in enumerate(col_widths):
        table.columns[i].width = Inches(width_in)
    heights = row_heights if row_heights is not None else [height / count] * count
    for i, row_height in enumerate(heights):
        table.rows[i].height = Inches(row_height)
    for c, header in enumerate(headers):
        _fill_cell(
            table.cell(0, c),
            header,
            size=font_size,
            bold=True,
            color=WHITE,
            fill=NAVY,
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
# Slide builders
# ---------------------------------------------------------------------------


def _slide_cover(prs: Presentation) -> None:
    """Slide 1: cover with tagline and Undo callout."""
    slide = _new_slide(prs)
    bg = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), SLIDE_W, SLIDE_H
    )
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()
    bg.shadow.inherit = False
    _add_textbox(
        slide,
        0.9,
        2.05,
        11.53,
        1.3,
        [
            Line(
                "AudioSuite-Pro",
                size=54,
                bold=True,
                color=WHITE,
                align=PP_ALIGN.CENTER,
                space_after=0,
            )
        ],
    )
    _add_textbox(
        slide,
        0.9,
        3.35,
        11.53,
        0.8,
        [
            Line(
                "A 33-tool audio workbench for the whole music library",
                size=22,
                color=LIGHT_BLUE,
                align=PP_ALIGN.CENTER,
                space_after=0,
            )
        ],
    )
    _add_textbox(
        slide,
        0.9,
        4.2,
        11.53,
        0.6,
        [
            Line(
                "Acquisition opportunity  |  December 2026",
                size=15,
                bold=True,
                color=WHITE,
                align=PP_ALIGN.CENTER,
                space_after=0,
            )
        ],
    )
    _add_textbox(
        slide,
        0.9,
        4.85,
        11.53,
        0.6,
        [
            Line(
                "Source, documentation, build system and brand - one "
                "transferable asset",
                size=13,
                color=LIGHT_BLUE,
                align=PP_ALIGN.CENTER,
                space_after=0,
            )
        ],
    )
    for left, accent in ((4.3165, REFINE), (5.9665, ENRICH), (7.6165, UTIL)):
        bar = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(left),
            Inches(6.35),
            Inches(1.4),
            Inches(0.09),
        )
        bar.fill.solid()
        bar.fill.fore_color.rgb = accent
        bar.line.fill.background()
        bar.shadow.inherit = False
    _add_textbox(
        slide,
        0.9,
        6.55,
        11.53,
        0.4,
        [
            Line(
                "Process  .  Repair  .  Analyse  .  Tag  .  Convert  .  Undo",
                size=12,
                color=LIGHT_BLUE,
                align=PP_ALIGN.CENTER,
                space_after=0,
            )
        ],
    )


def _slide_at_a_glance(prs: Presentation) -> None:
    """Slide 2: six headline metrics and the one-sentence case."""
    slide = _new_slide(prs)
    _add_title(
        slide,
        "The asset at a glance",
        "Every figure below is measured from the repository, not estimated",
    )
    cards = (
        ("33", "desktop tools", "one registry, one CLI, one driver", REFINE),
        (
            PRODUCTION_K,
            "lines of production Python",
            f"{TEST_K} lines of tests alongside",
            ENRICH,
        ),
        (TEST_COUNT, "automated tests", f"across {TEST_MODULES} test modules", UTIL),
        (
            str(LOCKED_PACKAGES),
            "locked dependencies",
            "one reproducible uv.lock",
            REFINE,
        ),
        (
            str(GUIDES),
            "user guides",
            "33 tools, driver, CLI reference, Glossary",
            ENRICH,
        ),
        ("4.0.0", "current release", "plan complete; dual changelog", UTIL),
    )
    for idx, (value, label, note, accent) in enumerate(cards):
        left = (0.55, 4.7, 8.85)[idx % 3]
        top = 1.35 if idx < 3 else 3.0
        _add_stat_card(slide, left, top, 3.9, 1.5, value, label, note, accent)
    _add_card(
        slide,
        0.55,
        4.85,
        12.2,
        1.55,
        "The one-sentence case",
        [
            Line(
                "A buyer is not acquiring an idea or a prototype. It is a finished, "
                "tested, documented Windows desktop suite of 33 audio tools with a "
                "shared engine, a batch driver, a scripting interface, an installer "
                "and the decision record that explains every design choice.",
                size=13,
                space_after=6,
            )
        ],
        NAVY,
        CARD_GREY,
        title_size=14,
        body_size=13,
    )
    _add_footer(slide, 2)


def _slide_what_it_is(prs: Presentation) -> None:
    """Slide 3: the three stages, the Undo tab and the Master Driver."""
    slide = _new_slide(prs)
    _add_title(
        slide,
        "What the product is",
        "Three stages of library work, a dedicated Undo tab, and a control "
        "centre that runs the stages as one job",
    )
    _add_card(
        slide,
        0.55,
        1.3,
        2.9,
        2.55,
        "REFINE",
        _bullets(
            "One tool, seven stages, a single decode/encode pass: declick, trim "
            "silence, reduce noise, parametric EQ, dynamics, enhance, normalise "
            "loudness.",
            "The lowest-quality-loss way to run several repairs at once.",
        ),
        REFINE,
        REFINE_LIGHT,
        body_size=11,
    )
    _add_card(
        slide,
        3.65,
        1.3,
        2.9,
        2.55,
        "ENRICH",
        _bullets(
            "11 tools that read the audio and write tags: BPM, tempo, key, mood, "
            "genre, artwork, lyrics, ReplayGain, fingerprints.",
            "Key and BPM write confidence tags; Stats exports Rekordbox XML.",
        ),
        ENRICH,
        ENRICH_LIGHT,
        body_size=11,
    )
    _add_card(
        slide,
        6.75,
        1.3,
        2.9,
        2.55,
        "UTIL",
        _bullets(
            "20 tools for conversion, ripping, splitting, joining, waveform "
            "editing, spectral repair, duplicate finding, statistics and tag "
            "surgery.",
            "The day-to-day retention layer.",
        ),
        UTIL,
        UTIL_LIGHT,
        body_size=11,
    )
    _add_card(
        slide,
        9.85,
        1.3,
        2.9,
        2.55,
        "UNDO",
        _bullets(
            "Undo Tag Edits restores tag edits, in-place audio writes byte for "
            "byte, moved files, copies made and files deleted by a saved run.",
            "Automatic snapshots; the last 50 runs kept; its own UNDO tab and "
            "standalone window.",
        ),
        NAVY,
        CARD_GREY,
        body_size=11,
    )
    _add_card(
        slide,
        0.55,
        4.2,
        12.2,
        1.85,
        "MASTER DRIVER - the control centre",
        [
            Line(
                "Select any combination of tools and the driver runs them as one "
                "batch in a declared, dependency-aware order: per-file error "
                "isolation (one bad file never aborts the run), retries, undo "
                "snapshots for every tag write and in-place repair, a dry-run "
                "mode, and a run report written beside the library. Its tabs are "
                "REFINE, ENRICH, UTIL (20 tools), UNDO (Undo Tag Edits alone) and "
                "SETTINGS.",
                size=12.5,
                space_after=6,
            )
        ],
        NAVY,
        CARD_GREY,
        title_size=14,
        body_size=12.5,
    )
    _add_footer(slide, 3)


def _slide_tool_families(prs: Presentation) -> None:
    """Slide 4: the 33 tools by family, including Undo and recovery."""
    slide = _new_slide(prs)
    _add_title(
        slide,
        "What is inside - 33 tools by family",
        "The breadth is the product: one library, one pass, no tool-switching tax",
    )
    _add_table(
        slide,
        0.55,
        1.4,
        12.2,
        4.2,
        ["Family", "Tools", "Representative tools", "Why it matters to a buyer"],
        [
            [
                "Repair & processing",
                "1 + 7 stages",
                "Audio Refinery: declick, trim, denoise, EQ, dynamics, enhance, "
                "normalise",
                "The hardest DSP to rebuild: real-time-safe, pedalboard/FFmpeg-"
                "backed, measured on decoded audio",
            ],
            [
                "Analysis & tagging",
                "11",
                "BPM, Tempo, Key, Mood, Fingerprinter, ReplayGain, Genre Sync, "
                "Album Art, Lyrics",
                "The recurring-value core: every track needs tags, and tags are "
                "what players and DJ software read",
            ],
            [
                "Library utilities",
                "20",
                "Format Converter, CD Ripper, Waveform Editor, Spectral Repair, "
                "Duplicate Finder, Track Splitter, Joiner, CUE, Stats, Tag Editor",
                "The retention layer: the chores a user does weekly, not once",
            ],
            [
                "Undo & recovery",
                "1",
                "Undo Tag Edits: automatic run snapshots, preview, restore, CLI",
                "The safety net most batch tools lack: restores tags, byte-for-byte "
                "in-place audio, moves, copies and deletions from its own UNDO tab",
            ],
        ],
        [2.35, 1.15, 4.5, 4.2],
        center_cols=(1,),
        row_heights=[0.6, 0.9, 0.9, 0.9, 0.9],
    )
    _add_textbox(
        slide,
        0.55,
        5.95,
        12.2,
        0.9,
        [
            Line(
                "Plus three CLI command groups (artwork extract/report, cue "
                "parse/generate/split, plugins) and a plugin system that adds "
                "third-party tools to the same registry, tabs and CLI. Undo Tag "
                "Edits sits on its own UNDO tab in the Master Driver.",
                size=11.5,
                italic=True,
                color=GREY_TEXT,
                space_after=0,
            )
        ],
    )
    _add_footer(slide, 4)


def _slide_pipeline(prs: Presentation) -> None:
    """Slide 5: pipeline flow, batch safety and headless operation."""
    slide = _new_slide(prs)
    _add_title(
        slide,
        "Why this is a pipeline, not 33 separate apps",
        "The engineering that takes years to get right is the part between the tools",
    )
    _add_flow(
        slide,
        0.55,
        1.4,
        12.2,
        0.75,
        ("Folder in", "REFINE", "ENRICH", "UTIL", "Run report"),
        font_size=12,
    )
    _add_card(
        slide,
        0.55,
        2.45,
        6.0,
        2.05,
        "Batch behaviour that already works",
        _bullets(
            "Declared run order plus hard dependency edges (Tempo after BPM).",
            "Per-file isolation and retry with backoff: one corrupt file is a "
            "skip, not a dead run.",
            "Dry run validates and decodes without writing anything.",
        ),
        NAVY,
        CARD_GREY,
        title_size=13.5,
        body_size=11,
    )
    _add_card(
        slide,
        6.75,
        2.45,
        6.0,
        2.05,
        "Safety that buyers usually have to add",
        _bullets(
            "Undo Tag Edits: every saved run is a previewable snapshot; restores "
            "tags, byte-for-byte in-place audio, file moves, copies and deletions "
            "from its own UNDO tab.",
            "Atomic replace on write; original tags preserved across a DSP pass.",
            "A per-run report beside the library, separate from the diagnostic log.",
        ),
        NAVY,
        CARD_GREY,
        title_size=13.5,
        body_size=11,
    )
    _add_card(
        slide,
        0.55,
        4.7,
        12.2,
        1.95,
        "Headless and scriptable, not GUI-only",
        [
            Line(
                "The same work runs from one command: audiosuite <command> "
                "<folder>. Every command accepts --json and emits a single "
                "document at the end - counters, log lines, skip reasons - and "
                "--json-schema publishes the machine-readable contract with "
                "recorded success and failure examples, so an integration can be "
                "written against real output rather than guesswork.",
                size=11.5,
                space_after=6,
            )
        ],
        UTIL,
        UTIL_LIGHT,
        title_size=13.5,
        body_size=11.5,
    )
    _add_footer(slide, 5)


def _slide_discipline(prs: Presentation) -> None:
    """Slide 6: engineering discipline metrics and quality gates."""
    slide = _new_slide(prs)
    _add_title(
        slide,
        "The differentiator: engineering discipline",
        "Home-grown software usually fails diligence here. This one is built to "
        "survive it",
    )
    cards = (
        ("0", "mypy errors", "strict mode, whole tree", ENRICH),
        ("0 / 0", "bandit High / Medium", "security screen every run", ENRICH),
        (
            f"{_coverage_floor()}%",
            "coverage floor",
            "enforced on the bare suite",
            UTIL,
        ),
        (
            str(_head_commit_count()),
            f"commits in {_commit_days()} days",
            "one continuous build cycle",
            NAVY,
        ),
    )
    for idx, (value, label, note, accent) in enumerate(cards):
        _add_stat_card(
            slide,
            (0.55, 3.64, 6.73, 9.82)[idx],
            1.35,
            2.9,
            1.45,
            value,
            label,
            note,
            accent,
        )
    _add_table(
        slide,
        0.55,
        3.05,
        12.2,
        3.2,
        ["Gate", "Tool", "What it enforces"],
        [
            [
                "Compile",
                "compileall",
                "Every module imports before a window can open; a syntax error "
                "fails at launch, not mid-run",
            ],
            [
                "Lint & format",
                "ruff (launchers included)",
                "One style across modules and the 34 top-level .pyw launchers",
            ],
            [
                "Types",
                "mypy --strict",
                "Every public definition annotated; no untyped public surface",
            ],
            [
                "Security",
                "bandit + pip-audit",
                "0 High / 0 Medium; the exported lock is audited, not just the "
                "virtualenv",
            ],
            [
                "Tests",
                "pytest + coverage",
                f"{TEST_COUNT} tests; skips are budgeted so a green run cannot "
                "quietly stop testing",
            ],
        ],
        [1.85, 3.15, 7.2],
    )
    _add_textbox(
        slide,
        0.55,
        6.4,
        12.2,
        0.5,
        [
            Line(
                "Audio changes are verified by decoding the result and measuring "
                "it - per-channel RMS, loudness, peak - never by reading back the "
                "state the code just wrote.",
                size=10.5,
                italic=True,
                color=GREY_TEXT,
                space_after=0,
            )
        ],
    )
    _add_footer(slide, 6)


def _slide_documentation(prs: Presentation) -> None:
    """Slide 7: existing documentation, guides and decision records."""
    slide = _new_slide(prs)
    _add_title(
        slide,
        "Documentation and onboarding are already paid for",
        "The hidden cost in a code acquisition is teaching the buyer's team "
        "what the code does",
    )
    _add_card(
        slide,
        0.55,
        1.3,
        6.0,
        2.15,
        f"{GUIDES} user guides",
        _bullets(
            "One .docx per tool, including Undo Tag Edits, generated from "
            "Markdown, with screenshots captured from the real windows - not "
            "mock-ups.",
            "A guide hub, a CLI command reference and a suite overview deck.",
        ),
        NAVY,
        CARD_GREY,
        title_size=14,
        body_size=11,
    )
    _add_card(
        slide,
        6.75,
        1.3,
        6.0,
        2.15,
        "A real documentation site",
        _bullets(
            "Sphinx/MyST build with an API reference generated from docstrings.",
            "Pages for security, resilience, plugins, release process and error "
            "messages.",
        ),
        NAVY,
        CARD_GREY,
        title_size=14,
        body_size=11,
    )
    _add_card(
        slide,
        0.55,
        3.6,
        6.0,
        2.15,
        "A machine-readable CLI contract",
        _bullets(
            "--json-schema ships in the wheel and is validated against recorded "
            "payloads in CI.",
            "A partner can integrate without reading the source.",
        ),
        NAVY,
        CARD_GREY,
        title_size=14,
        body_size=11,
    )
    _add_card(
        slide,
        6.75,
        3.6,
        6.0,
        2.15,
        f"Two changelogs and {DECISION_RECORDS} decision records",
        _bullets(
            "User-visible history and developer-facing history kept apart, per "
            "release.",
            f"{PLAN_RECORDS} PLAN records and {AUDIT_RECORDS} audits carry the "
            "reasoning, including the defects and why each fix took the shape "
            "it did.",
        ),
        NAVY,
        CARD_GREY,
        title_size=14,
        body_size=11,
    )
    _add_textbox(
        slide,
        0.55,
        5.95,
        12.2,
        0.6,
        [
            Line(
                f"{MARKDOWN_LINES} lines of Markdown across the tree.",
                size=11,
                italic=True,
                color=GREY_TEXT,
                space_after=0,
            )
        ],
    )
    _add_footer(slide, 7)


def _slide_architecture(prs: Presentation) -> None:
    """Slide 8: the four reusable architecture patterns."""
    slide = _new_slide(prs)
    _add_title(
        slide,
        "Architecture a new team can extend",
        "Four patterns account for the whole suite; adding a tool is a checklist, "
        "not surgery",
    )
    _add_card(
        slide,
        0.55,
        1.3,
        6.0,
        2.5,
        "One registry is the source of truth",
        _bullets(
            "A manifest declares each tool's id, name, category, CLI command and "
            "display order.",
            "The README table, docs index, GUI tabs, batch order and CLI help are "
            "all generated from it.",
            "A new tool appears in the right tab, in the right order, with no UI "
            "code edited.",
            "The same manifest drives the generated README index, the docs index "
            "and the CLI reference lock.",
        ),
        ENRICH,
        ENRICH_LIGHT,
        title_size=13.5,
        body_size=11.5,
    )
    _add_card(
        slide,
        6.75,
        1.3,
        6.0,
        2.5,
        "One shared layer, enforced",
        _bullets(
            "Filename safety, format matrix, FFmpeg resolution, secure subprocess, "
            "config, logging, decode-for-analysis.",
            "A reuse lock fails the build when a module grows a private copy of "
            "one of those capabilities.",
            "One FFmpeg resolver, one format matrix, one filename rule set - "
            "imported, never re-implemented.",
        ),
        ENRICH,
        ENRICH_LIGHT,
        title_size=13.5,
        body_size=11.5,
    )
    _add_card(
        slide,
        0.55,
        3.95,
        6.0,
        2.5,
        "One per-file workflow",
        _bullets(
            "BaseFileProcessor owns discovery, the worker pool, progress, retries, "
            "undo snapshots and the in-place write path.",
            "A tool plugs in a DSP callable and inherits the rest.",
            "Undo snapshots and the run report are inherited too; Undo Tag Edits "
            "previews and restores a saved run from the UNDO tab.",
        ),
        ENRICH,
        ENRICH_LIGHT,
        title_size=13.5,
        body_size=11.5,
    )
    _add_card(
        slide,
        6.75,
        3.95,
        6.0,
        2.5,
        "A plugin system that is data, not code",
        _bullets(
            "plugins/*/MANIFEST.toml is parsed and validated at discovery time "
            "with no plugin module imported, so a broken third-party plugin "
            "cannot take down --help.",
            "Enablement is a suite preference, never a field a plugin can set on "
            "itself.",
            "A plugin's tools join the same tabs, batch order and CLI as "
            "first-party tools.",
        ),
        ENRICH,
        ENRICH_LIGHT,
        title_size=13.5,
        body_size=11.5,
    )
    _add_footer(slide, 8)


def _slide_distribution(prs: Presentation) -> None:
    """Slide 9: distribution, packaging and the deliberate gap."""
    slide = _new_slide(prs)
    _add_title(
        slide,
        "Distribution and packaging are done",
        "The buyer can ship on day one; nothing here is a prototype shell",
    )
    _add_textbox(
        slide,
        0.55,
        1.3,
        12.2,
        4.1,
        [
            Line(
                "Installable wheel and console script: audiosuite-pro builds as a "
                "standard Python package with a py.typed marker (PEP 561), so "
                "downstream code type-checks against the real signatures.",
                size=12.5,
                marker=MARKER,
                space_after=10,
            ),
            Line(
                f"Reproducible environment: uv.lock pins {LOCKED_PACKAGES} "
                "packages, with CI resolving and auditing that exact graph "
                "rather than whatever a laptop happened to install.",
                size=12.5,
                marker=MARKER,
                space_after=10,
            ),
            Line(
                "Windows installer: an Inno Setup build stages a bundled CPython "
                "runtime, Start-menu shortcuts and an uninstaller, and can bundle "
                "ffmpeg/ffprobe.",
                size=12.5,
                marker=MARKER,
                space_after=10,
            ),
            Line(
                "Offline-first: no telemetry, no licence server, no cloud "
                "dependency. The only network calls are the optional metadata "
                "lookups (AcoustID, MusicBrainz, Fanart.tv, LRCLIB) which degrade "
                "to a per-file skip.",
                size=12.5,
                marker=MARKER,
                space_after=10,
            ),
            Line(
                "Format surface: 16 audio containers, including MP3, FLAC, OGG, "
                "Opus, M4A/MP4, WAV, AIFF, WavPack, APE and WMA, with per-format "
                "tag handlers behind one factory.",
                size=12.5,
                marker=MARKER,
                space_after=6,
            ),
        ],
    )
    _add_card(
        slide,
        0.55,
        5.5,
        12.2,
        1.15,
        "What is deliberately not provided",
        [
            Line(
                "A commercial layer: no entitlement, billing, update feed, "
                "telemetry or crash reporting. That is the buyer's build, and it "
                "is the main reason this is priced as an asset rather than a "
                "business.",
                size=11,
                space_after=6,
            )
        ],
        GOLD,
        GOLD_LIGHT,
        title_size=13,
        body_size=11,
    )
    _add_footer(slide, 9)


def _slide_part_two(prs: Presentation) -> None:
    """Slide 10: part-two section divider."""
    slide = _new_slide(prs)
    bg = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), SLIDE_W, SLIDE_H
    )
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()
    bg.shadow.inherit = False
    rule = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.95), Inches(2.55), Inches(2.2), Inches(0.045)
    )
    rule.fill.solid()
    rule.fill.fore_color.rgb = WHITE
    rule.line.fill.background()
    rule.shadow.inherit = False
    _add_textbox(
        slide,
        0.95,
        2.85,
        11.4,
        3.0,
        [
            Line("PART TWO", size=15, bold=True, color=LIGHT_BLUE, space_after=10),
            Line(
                "The commercial case",
                size=38,
                bold=True,
                color=WHITE,
                space_after=12,
            ),
            Line(
                "Routes to market, the honest limitations, the licence, and how "
                "the number is built",
                size=16,
                color=LIGHT_BLUE,
                space_after=0,
            ),
        ],
    )


def _slide_routes(prs: Presentation) -> None:
    """Slide 11: routes to market."""
    slide = _new_slide(prs)
    _add_title(
        slide,
        "Five commercial routes are open",
        "The suite is a finished engine; the buyer chooses which vehicle to bolt on",
    )
    _add_table(
        slide,
        0.55,
        1.4,
        12.2,
        4.9,
        ["Route", "What the buyer does", "Time to revenue", "Fit"],
        [
            [
                "Paid desktop edition",
                "Sell installed binaries with support and updates; GPL source "
                "offered to each recipient",
                "1-3 months",
                "Needs marketing muscle; steady margin per seat",
            ],
            [
                "Hosted batch service",
                "Operate the suite as a paid service; GPL-3 has no network "
                "clause, so operating it does not trigger source disclosure",
                "2-4 months",
                "Recurring revenue, no desktop support burden",
            ],
            [
                "Open-core",
                "Keep the GPL engine, build new proprietary cloud, DAW or "
                "catalogue integrations on top",
                "4-9 months",
                "Highest ceiling; needs engineering capacity",
            ],
            [
                "OEM / integration",
                "Embed the pipeline inside an existing audio or catalogue product",
                "3-6 months",
                "Fastest distribution; lowest price per seat",
            ],
            [
                "Migration services",
                "Use the suite to deliver paid library-migration and digitisation "
                "projects",
                "2-6 weeks",
                "Immediate cash; does not scale",
            ],
        ],
        [2.3, 5.1, 1.35, 3.45],
        center_cols=(2,),
    )
    _add_textbox(
        slide,
        0.55,
        6.45,
        12.2,
        0.5,
        [
            Line(
                "These are not mutually exclusive: services fund the product, OEM "
                "buys distribution, hosting compounds.",
                size=10.5,
                italic=True,
                color=GREY_TEXT,
                space_after=0,
            )
        ],
    )
    _add_footer(slide, 11)


def _slide_limitations(prs: Presentation) -> None:
    """Slide 12: honest limitations and cost to close."""
    slide = _new_slide(prs)
    _add_title(
        slide,
        "What a buyer should know before bidding",
        "Stated plainly, with the cost to close - the diligence questions, "
        "answered in advance",
    )
    _add_table(
        slide,
        0.55,
        1.35,
        12.2,
        4.95,
        ["Limitation", "Where it stands today", "Cost to close", "Borne by"],
        [
            [
                "Desktop UI",
                "Tkinter: fast, functional, visually dated against modern "
                "commercial tools",
                "80-200 h reskin; 600-1,200 h for a web UI",
                "Buyer",
            ],
            [
                "Platform",
                "Windows-first; 32 of 33 tools have a portable core, macOS never "
                "exercised, CD Ripper is Windows-only",
                "200-400 h to certify macOS/Linux",
                "Buyer",
            ],
            [
                "Licence",
                "GPL-3.0-or-later; mutagen (GPL-2+) and pedalboard (GPL-3) block "
                "a closed-source build",
                "150-350 h to replace both libraries",
                "Shared",
            ],
            [
                "Packaging",
                "Inno installer is unsigned and ffmpeg is optional, not bundled",
                "~£200-400/yr certificate + 4-8 h",
                "Buyer",
            ],
            [
                "Commercial layer",
                "No entitlement, billing, telemetry or crash reporting",
                "60-120 h",
                "Buyer",
            ],
            [
                "Traction",
                "No users, revenue, brand or support history",
                "Go-to-market investment",
                "Buyer",
            ],
            [
                "History & bus factor",
                "Single author, one continuous 13-week build cycle",
                "Handover period plus retainer",
                "Shared",
            ],
        ],
        [2.3, 5.35, 2.85, 1.7],
        font_size=10,
    )
    _add_footer(slide, 12)


def _slide_licensing(prs: Presentation) -> None:
    """Slide 13: licensing and IP position."""
    slide = _new_slide(prs)
    _add_title(
        slide,
        "Licensing and IP: what a buyer actually gets",
        "The single largest factor in price - so it is stated up front, not "
        "discovered in diligence",
    )
    _add_card(
        slide,
        0.55,
        1.3,
        3.9,
        4.3,
        "Transfers cleanly",
        _bullets(
            "Copyright in all first-party code - "
            f"{PRODUCTION_ROUND} lines across {PACKAGES} packages.",
            "All documentation, guides, screenshots and the docs site sources.",
            "Build, CI, installer and release tooling, plus uv.lock and "
            f"{DECISION_RECORDS} decision records.",
            "The name and goodwill, subject to a trademark check.",
        ),
        ENRICH,
        ENRICH_LIGHT,
        title_size=14,
        body_size=12,
    )
    _add_card(
        slide,
        4.7,
        1.3,
        3.9,
        4.3,
        "Is constrained by GPL",
        _bullets(
            "The suite is GPL-3.0-or-later, chosen because pedalboard is GPL-3 "
            "and mutagen is GPL-2+.",
            "Distributing binaries therefore requires offering the corresponding "
            "source to each recipient.",
            "A proprietary desktop product is not available without replacing "
            "both libraries.",
            "That is a real constraint, and it is priced in rather than hidden.",
        ),
        RED,
        RED_LIGHT,
        title_size=14,
        body_size=12,
    )
    _add_card(
        slide,
        8.85,
        1.3,
        3.9,
        4.3,
        "Stays open anyway",
        _bullets(
            "Hosted operation: GPL-3 has no network-use clause (unlike AGPL), so "
            "a service need not publish modifications.",
            "Paid support, updates, training and migration work.",
            "Open-core: new proprietary modules written fresh can sit beside a "
            "GPL core.",
            "OEM into a product that is already GPL-compatible.",
        ),
        UTIL,
        UTIL_LIGHT,
        title_size=14,
        body_size=12,
    )
    _add_textbox(
        slide,
        0.55,
        6.4,
        12.2,
        0.5,
        [
            Line(
                "Diligence-ready: no runtime secrets are tracked (verified by "
                "scanning the working tree); key files and API keys are gitignored; "
                "the two author identities in the history are reconciled in the "
                "data room.",
                size=9.5,
                italic=True,
                color=GREY_TEXT,
                space_after=0,
            )
        ],
    )
    _add_footer(slide, 13)


def _slide_valuation(prs: Presentation) -> None:
    """Slide 14: valuation lenses, range and upside."""
    slide = _new_slide(prs)
    _add_title(
        slide,
        "How the number is built",
        "Three lenses; a code asset without users is priced off the first and the "
        "third, never the second",
    )
    _add_table(
        slide,
        0.55,
        1.4,
        12.2,
        2.9,
        ["Lens", "Figure", "What it measures"],
        [
            [
                "Replacement cost",
                REPLACEMENT_RANGE,
                "Engineering hours to commission an equivalent, tested and "
                "documented asset at contract rates",
            ],
            [
                "Pre-revenue code market",
                "Well below replacement cost",
                "Assets with no users, revenue or brand trade at a fraction of "
                "rebuild cost; scale earns a premium, the absence of traction "
                "caps it",
            ],
            [
                "Strategic value",
                "£60k - 90k",
                "What a buyer with distribution and a GTM plan can pay for a head "
                "start on 3.5-4 person-years of work",
            ],
        ],
        [2.25, 3.3, 6.65],
    )
    _add_card(
        slide,
        0.55,
        4.55,
        7.85,
        2.1,
        "Indicative transaction range",
        [
            Line(
                "£60k - 90k for an asset purchase with a 90-day handover and a "
                "support retainer; £30k - 45k for an exclusive licence by segment; "
                "higher only with an earn-out tied to the buyer's first revenue.",
                size=12,
                space_after=6,
            ),
            Line(
                "Priced against rebuild cost, discounted for the GPL licence, the "
                "absent commercial layer and the single-author history.",
                size=12,
                italic=True,
                color=GREY_TEXT,
                space_after=6,
            ),
        ],
        NAVY,
        CARD_GREY,
        title_size=14,
        body_size=12,
    )
    _add_card(
        slide,
        8.6,
        4.55,
        4.15,
        2.1,
        "If commercialised first",
        [
            Line(
                "At £50k ARR, a desktop or hosted product of this scope is "
                "typically valued at 2-4x revenue: £100k - 200k.",
                size=11,
                space_after=6,
            ),
            Line(
                "That path needs 12-18 months and £15k - 30k of productising.",
                size=11,
                italic=True,
                color=GREY_TEXT,
                space_after=6,
            ),
        ],
        GOLD,
        GOLD_LIGHT,
        title_size=14,
        body_size=11,
    )
    _add_footer(slide, 14)


def _slide_process(prs: Presentation) -> None:
    """Slide 15: process, data room, handover and next step."""
    slide = _new_slide(prs)
    _add_title(
        slide,
        "Process and what sits in the data room",
        "A four-week, off-market process keeps the diligence cost low on both sides",
    )
    _add_flow(
        slide,
        0.55,
        1.4,
        12.2,
        0.75,
        ("NDA & brief", "Guided demo", "Code review", "Offer & handover"),
        font_size=11.5,
    )
    _add_card(
        slide,
        0.55,
        2.45,
        6.0,
        3.0,
        "In the data room",
        _bullets(
            "Full repository with history, build and release tooling.",
            "Metrics pack: LOC, tests, coverage table, dependency audit, licence "
            "inventory.",
            f"Documentation: {GUIDES} guides, docs site, CLI schema, both "
            f"changelogs, {DECISION_RECORDS} decision records.",
            "Three demo libraries with before/after audio and the run reports that "
            "produced them.",
            "IP declaration, third-party licence statement, secret-scan result.",
        ),
        NAVY,
        CARD_GREY,
        title_size=13.5,
        body_size=11.5,
    )
    _add_card(
        slide,
        6.75,
        2.45,
        6.0,
        3.0,
        "Handover",
        _bullets(
            "90 days of author availability for questions, builds and a recorded "
            "walkthrough.",
            "Optional 6-month retainer for bug fixes and a first release under the "
            "buyer's brand.",
            "Optional paid scoping of the commercial layer, macOS certification or "
            "the relicense.",
        ),
        UTIL,
        UTIL_LIGHT,
        title_size=13.5,
        body_size=11.5,
    )
    _add_card(
        slide,
        0.55,
        5.6,
        12.2,
        1.1,
        "Next step",
        [
            Line(
                "A 45-minute guided demo on a real library, then repository access "
                "under NDA. Asking range and structure are discussed after the code "
                "review, not before.",
                size=12,
                space_after=6,
            )
        ],
        ENRICH,
        ENRICH_LIGHT,
        title_size=13,
        body_size=12,
    )
    _add_footer(slide, 15)


def build_deck() -> Presentation:
    """Build and return the 15-slide buyer presentation."""
    prs = _new_presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    builders = (
        _slide_cover,
        _slide_at_a_glance,
        _slide_what_it_is,
        _slide_tool_families,
        _slide_pipeline,
        _slide_discipline,
        _slide_documentation,
        _slide_architecture,
        _slide_distribution,
        _slide_part_two,
        _slide_routes,
        _slide_limitations,
        _slide_licensing,
        _slide_valuation,
        _slide_process,
    )
    for builder in builders:
        builder(prs)
    return prs


def main(argv: Sequence[str] | None = None) -> int:
    """Write the buyer deck and return 0 on success."""
    parser = argparse.ArgumentParser(
        description="Generate the AudioSuite-Pro sale buyer presentation."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DECK_PATH,
        help="Where to write the .pptx (default: sale pack deck).",
    )
    args = parser.parse_args(argv)
    output: Path = args.output
    prs = build_deck()
    output.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output))
    print(f"[OK] Wrote {output} ({len(prs.slides)} slides)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
