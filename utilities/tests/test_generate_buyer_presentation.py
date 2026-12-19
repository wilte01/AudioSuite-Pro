"""Tests for ``utilities/generate_buyer_presentation.py``.

The buyer deck is a generated sales artefact.  These tests hold its 15-slide
structure, the Undo Tag Edits callouts and the ``--output`` CLI path so future
edits cannot silently drop the safety story or the reproducible build.

Changed in 3.6.0: new file - locks the generated 15-slide buyer deck, its Undo
callouts and the CLI write path.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pptx import Presentation

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from utilities import generate_buyer_presentation as gen  # noqa: E402


def _slide_texts(prs: Presentation) -> list[str]:
    """Return every text frame's text for each slide, in order."""
    texts: list[str] = []
    for slide in prs.slides:
        parts: list[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip():
                parts.append(shape.text_frame.text)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    parts.extend(cell.text for cell in row.cells)
        texts.append("\n".join(parts))
    return texts


def test_build_deck_has_fifteen_slides_and_cover_metrics() -> None:
    prs = gen.build_deck()
    assert len(prs.slides) == 15
    assert prs.slide_width == gen.SLIDE_W
    assert prs.slide_height == gen.SLIDE_H
    texts = _slide_texts(prs)
    assert "AudioSuite-Pro" in texts[0]
    assert "33-tool audio workbench" in texts[0]
    assert "33\ndesktop tools\none registry, one CLI, one driver" in texts[1]
    assert (
        f"{gen.TEST_COUNT}\nautomated tests\nacross {gen.TEST_MODULES} test modules"
        in texts[1]
    )
    assert "36\nuser guides" in texts[1]
    assert "What is inside - 33 tools by family" in texts[3]


def test_undo_callouts_are_preserved() -> None:
    texts = _slide_texts(gen.build_deck())
    assert "Convert  .  Undo" in texts[0]
    assert "UNDO" in texts[2]
    assert "UTIL (20 tools), UNDO (Undo Tag Edits alone) and SETTINGS" in texts[2]
    assert "Undo & recovery" in texts[3]
    assert (
        "Undo & recovery\n1\nUndo Tag Edits: automatic run snapshots, preview, "
        "restore, CLI" in texts[3]
    )
    assert "Undo Tag Edits: every saved run is a previewable snapshot" in texts[4]
    assert "including Undo Tag Edits" in texts[6]
    assert "Undo snapshots and the run report are inherited too" in texts[7]
    assert "previews and restores a saved run from the UNDO tab" in texts[7]


def test_documentation_counts_and_markdown_figure() -> None:
    texts = _slide_texts(gen.build_deck())
    assert "36 user guides" in texts[6]
    assert "Two changelogs and 54 decision records" in texts[6]
    assert "49 PLAN records and 5 audits" in texts[6]
    assert f"{gen.MARKDOWN_LINES} lines of Markdown across the tree." in texts[6]


def test_divider_has_no_footer_and_other_slides_do() -> None:
    prs = gen.build_deck()
    for number, slide in enumerate(prs.slides, start=1):
        footer_present = any(
            shape.has_text_frame and shape.text_frame.text == gen.FOOTER_TEXT
            for shape in slide.shapes
        )
        if number in (1, 10):
            assert not footer_present
        else:
            assert footer_present


def test_main_writes_deck_to_requested_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "nested" / "buyer.pptx"
    assert gen.main(["--output", str(output)]) == 0
    assert output.exists()
    written = capsys.readouterr().out
    assert "[OK]" in written
    assert "15 slides" in written
    assert len(Presentation(output).slides) == 15
