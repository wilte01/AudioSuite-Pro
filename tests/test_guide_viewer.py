"""Locks for the standard-library guide reader, GuideLink and Quick Help.

Phase 1 of PLAN_2026-12-16_ui_explanations_to_guides.md adds an in-app section
reader that uses only ``zipfile`` and ``xml.etree.ElementTree``, the shared
``GuideLink`` widget, and Quick Help as a compact section index.  These tests
cover extraction (headings, bullets, tables, figures, anchors), fallback
messages that never raise, the reader's window buttons, and the Quick Help
index on real Tk widgets.

Changed in 3.5.1: new file - reader, widget and Quick Help locks for Phase 1
(PLAN_2026-12-16_ui_explanations_to_guides.md). Follow-up locks the rejection
of DTD-bearing document XML.
"""

from __future__ import annotations

import ast
import tkinter as tk
import zipfile
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from audio_suite_shared import guide_viewer, platform_utils, styles, ui_helpers
from audio_suite_shared.guide_links import GUIDE_TARGETS, get_target, quick_help_targets
from audio_suite_shared.guide_viewer import (
    ANCHOR_MISSING_NOTE,
    GuideSectionWindow,
    SectionRead,
    display_text,
    read_docx,
    read_target_section,
)
from audio_suite_shared.suite_app import SuiteApp
from audio_suite_shared.ui_common import GuideLink

REPO_ROOT = Path(__file__).resolve().parent.parent
_W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def _paragraph(text: str = "", style: str = "") -> str:
    """Return one WordprocessingML paragraph."""
    properties = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f'<w:p>{properties}<w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'


def _write_docx(path: Path, body: str) -> None:
    """Write a minimal ``.docx`` archive with *body* XML."""
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f"<w:document {_W}><w:body>{body}</w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", document)


def _descendants(widget: tk.Misc) -> list[tk.Misc]:
    """Return every descendant widget of *widget*."""
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        found.append(child)
        found.extend(_descendants(child))
    return found


class TestDocxExtraction:
    """Headings, lists, tables, figures and anchors come from document XML."""

    @pytest.fixture()
    def sample_docx(self, tmp_path: Path) -> Path:
        path = tmp_path / "sample_guide.docx"
        table = (
            "<w:tbl><w:tr>"
            "<w:tc>" + _paragraph("Cell A") + "</w:tc>"
            "<w:tc>" + _paragraph("Cell B") + "</w:tc>"
            "</w:tr></w:tbl>"
        )
        body = "".join(
            [
                _paragraph("Details", "Heading1"),
                _paragraph("Alpha line"),
                _paragraph("Beta bullet", "ListBullet"),
                "<w:p><w:r><w:drawing/></w:r></w:p>",
                table,
                _paragraph("Subheading", "Heading2"),
                _paragraph("Nested line"),
                _paragraph("Next section", "Heading1"),
                _paragraph("Outside line"),
            ]
        )
        _write_docx(path, body)
        return path

    def test_extracts_heading_body_until_next_same_level_heading(
        self, sample_docx: Path
    ) -> None:
        result = read_docx(sample_docx, "Details")
        assert result.section is not None, result.error
        section = result.section
        assert section.heading == "Details"
        assert section.level == 1
        assert section.anchor_found is True
        assert [(block.kind, block.text) for block in section.blocks] == [
            ("paragraph", "Alpha line"),
            ("bullet", "Beta bullet"),
            ("figure", "Figure in full guide"),
            ("table", "Cell A | Cell B"),
            ("heading", "Subheading"),
            ("paragraph", "Nested line"),
        ]
        text, span = display_text(result)
        assert span is None
        assert "Alpha line" in text
        assert "Beta bullet" in text
        assert "Cell A | Cell B" in text
        assert "[Figure in full guide]" in text
        assert "Outside line" not in text

    def test_anchor_finds_its_block_and_highlight_span(self, sample_docx: Path) -> None:
        result = read_docx(sample_docx, "Details", "Beta bullet")
        assert result.section is not None, result.error
        assert result.section.anchor_found is True
        assert result.section.anchor_block == 1
        text, span = display_text(result)
        assert span is not None
        start, end = span
        assert "Beta bullet" in text[start:end]
        assert text[start:end].endswith("Beta bullet")

    def test_missing_anchor_still_shows_the_section(self, sample_docx: Path) -> None:
        result = read_docx(sample_docx, "Details", "No such anchor")
        assert result.section is not None, result.error
        assert result.section.anchor_found is False
        assert result.section.anchor_block is None
        text, span = display_text(result)
        assert span is None
        assert ANCHOR_MISSING_NOTE in text
        assert "Alpha line" in text

    def test_missing_heading_returns_a_message(self, sample_docx: Path) -> None:
        result = read_docx(sample_docx, "Not There")
        assert result.section is None
        assert "Not There" in result.error
        assert "sample_guide.docx" in result.error

    def test_missing_file_and_bad_archive_never_raise(self, tmp_path: Path) -> None:
        missing = read_docx(tmp_path / "absent.docx", "Details")
        assert missing.section is None
        assert "could not be found" in missing.error

        broken = tmp_path / "broken.docx"
        broken.write_bytes(b"not a zip archive")
        bad = read_docx(broken, "Details")
        assert bad.section is None
        assert "could not be read" in bad.error

    def test_dtd_bearing_document_xml_is_rejected(self, tmp_path: Path) -> None:
        path = tmp_path / "dtd.docx"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(
                "word/document.xml",
                "<!DOCTYPE x [<!ENTITY e 'x'>]><w:document/>",
            )
        result = read_docx(path, "Details")
        assert result.section is None
        assert "could not be read" in result.error

    def test_reader_source_uses_only_the_standard_library(self) -> None:
        source = (REPO_ROOT / "audio_suite_shared" / "guide_viewer.py").read_text(
            encoding="utf-8"
        )
        tree = ast.parse(source)
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        assert "docx" not in imported, "the runtime reader must not import python-docx"
        assert {"zipfile", "xml"} <= imported

    def test_read_target_section_without_a_guide_file(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(platform_utils, "resolve_guide_path", lambda _name: None)
        result = read_target_section(get_target("tempo_analyzer.overview"))
        assert result.section is None
        assert "Tempo_Analyzer_User_Guide.docx" in result.error


class TestGuideLinkAndReaderWindow:
    """The widget opens its target and the reader window offers its buttons."""

    def test_guide_link_defaults_to_guide_and_invokes_the_reader(
        self, parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        opened: list[tuple[str, tk.Misc]] = []
        monkeypatch.setattr(
            guide_viewer,
            "open_target",
            lambda key, *, parent: opened.append((key, parent)),
        )
        link = GuideLink(parent, "tempo_analyzer.overview")
        assert str(link.cget("text")) == "Guide"
        assert link.target_key == "tempo_analyzer.overview"
        assert link.bind("<Return>"), "GuideLink must be operable from the keyboard"
        link.invoke()
        assert opened == [("tempo_analyzer.overview", link.winfo_toplevel())]

    def test_guide_link_rejects_an_unregistered_key(self, parent: tk.Frame) -> None:
        with pytest.raises(KeyError):
            GuideLink(parent, "not.a.registered.target")

    def test_reader_window_shows_section_and_opens_full_guide_and_glossary(
        self,
        tk_root: tk.Tk,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        open_help = MagicMock()
        glossary = MagicMock()
        monkeypatch.setattr(platform_utils, "open_help", open_help)
        monkeypatch.setattr(ui_helpers, "open_help_guide", glossary)
        window = GuideSectionWindow(tk_root, get_target("tempo_analyzer.overview"))
        try:
            assert window.window.title() == "Tempo Analyzer \u2014 Overview"
            text = window.text.get("1.0", "end-1c")
            assert "Overview" in text
            assert "tempo" in text.casefold()
            window.open_button.invoke()
            open_help.assert_called_once_with("Tempo_Analyzer_User_Guide.docx")
            window.glossary_button.invoke()
            glossary.assert_called_once_with(platform_utils.GLOSSARY_GUIDE, None)
        finally:
            if window.window in tk_root.winfo_children():
                window.window.destroy()

    def test_reader_window_highlights_the_anchor(
        self, tk_root: tk.Tk, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(styles, "FG_MAIN", "#ffffff")
        window = GuideSectionWindow(
            tk_root, get_target("album_art_normalizer.setup.recursive")
        )
        try:
            text = window.text.get("1.0", "end-1c")
            assert "Include subfolders" in text
            ranges = window.text.tag_ranges("anchor")
            assert ranges, "the anchor line should be highlighted"
            assert window.text.tag_cget("anchor", "background") == "#fff3b0"
            assert window.text.tag_cget("anchor", "foreground") == "#000000"
        finally:
            if window.window in tk_root.winfo_children():
                window.window.destroy()

    def test_reader_fallback_never_raises_and_close_works(
        self, tk_root: tk.Tk, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            guide_viewer,
            "read_target_section",
            lambda _target: SectionRead(
                None,
                "The section 'Overview' was not found in\n"
                "BPM_Analyzer_User_Guide.docx.",
            ),
        )
        window = GuideSectionWindow(tk_root, get_target("bpm_analyzer.overview"))
        try:
            assert "was not found" in window.text.get("1.0", "end-1c")
            window.close_button.invoke()
            assert window.window not in tk_root.winfo_children()
        finally:
            if window.window in tk_root.winfo_children():
                window.window.destroy()


class TestQuickHelpSectionIndex:
    """Quick Help lists registered section links instead of the old prose."""

    def test_quick_help_is_a_compact_section_index(self, tk_root: tk.Tk) -> None:
        app = object.__new__(SuiteApp)
        app.root = tk_root
        app.title = "Tempo Analyzer"
        app.guide_name = "Tempo_Analyzer_User_Guide.docx"
        app._open_help = MagicMock()
        app._open_glossary_standard = MagicMock()
        before = set(tk_root.winfo_children())

        SuiteApp._quick_help(app)

        windows = [
            child
            for child in tk_root.winfo_children()
            if child not in before and isinstance(child, tk.Toplevel)
        ]
        assert len(windows) == 1, "Quick Help did not open one window"
        window = windows[0]
        try:
            expected = quick_help_targets(app.guide_name)
            links = [
                child for child in _descendants(window) if isinstance(child, GuideLink)
            ]
            assert [(link.cget("text"), link.target_key) for link in links] == list(
                expected
            )
            assert all(link.target_key in GUIDE_TARGETS for link in links)
            assert any(link.target_key.endswith(".overview") for link in links)

            buttons = {
                str(child.cget("text")): child
                for child in _descendants(window)
                if isinstance(child, tk.Button)
            }
            assert {"Full guide", "Glossary", "Close"} <= set(buttons)
            all_text = "\n".join(
                str(child.cget("text"))
                for child in _descendants(window)
                if isinstance(child, (tk.Button, tk.Label))
            )
            assert "1. Setup: choose the folder" not in all_text
            assert "The Help button opens the full guide" not in all_text
            assert "Reads the tempo of each file in the folder" not in all_text

            buttons["Full guide"].invoke()
            app._open_help.assert_called_once_with()
            buttons["Glossary"].invoke()
            app._open_glossary_standard.assert_called_once_with()
            buttons["Close"].invoke()
            assert window not in tk_root.winfo_children()
        finally:
            if window in tk_root.winfo_children():
                window.destroy()
