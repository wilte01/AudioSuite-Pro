"""Read one user-guide section from a shipped ``.docx`` and show it in the app.

The reader uses only the standard library (``zipfile`` and
``xml.etree.ElementTree``): the installer ships ``.docx`` files and does not
ship ``python-docx`` at runtime.  It extracts the requested heading and its
body until the next heading of the same or a higher level, finds the optional
anchor line, and shows read-only selectable text with buttons for the full
guide and the glossary.

Changed in 3.5.1: new module - standard-library section reader and fallback
window for the shared Guide link (PLAN_2026-12-16_ui_explanations_to_guides.md,
Phase 1).
Changed in 3.5.1: the highlighted anchor line uses explicit dark text on its
pale-yellow fill, so the line stays readable in Dark mode.
Changed in 3.5.1: ``open_quick_help`` is the shared Quick Help section-index
window, used by SuiteApp and CD Ripper.
"""

from __future__ import annotations

import re
import tkinter as tk
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import platform_utils, styles, ui_helpers
from .guide_links import GuideTarget, get_target, quick_help_targets
from .ui_common import GuideLink

_W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_NS = {"w": _W_NS}
_HEADING_STYLE = re.compile(r"Heading(\d+)$")

#: Shown when an anchor is no longer in its section.  The tests forbid shipping
#: such a target, but a reader copy edited by hand still opens politely.
ANCHOR_MISSING_NOTE = (
    "Target line not found in this section; opened at the section start."
)

#: Anchor highlight: pale-yellow fill with dark text in both themes.
ANCHOR_BACKGROUND = "#fff3b0"
ANCHOR_FOREGROUND = "#000000"


@dataclass(frozen=True)
class GuideBlock:
    """One rendered element inside a guide section.

    Attributes:
        kind: ``heading``, ``paragraph``, ``bullet``, ``table`` or ``figure``.
        text: Visible text.  A skipped image block carries ``Figure in full guide``.
    """

    kind: str
    text: str


@dataclass(frozen=True)
class GuideSection:
    """The extracted guide section and its anchor result.

    Attributes:
        guide_file: Shipped guide filename.
        heading: Heading text that opened the section.
        level: Heading level (1 for ``##``, 2 for ``###``, 3 for ``####``).
        blocks: Body blocks in document order, excluding the section heading.
        anchor_found: Whether the requested anchor starts a block.
        anchor_warning: User-facing note when the anchor is missing.
        anchor_block: Index in :attr:`blocks` of the anchor line, if found.
    """

    guide_file: str
    heading: str
    level: int
    blocks: tuple[GuideBlock, ...]
    anchor_found: bool = True
    anchor_warning: str = ""
    anchor_block: int | None = None


@dataclass(frozen=True)
class SectionRead:
    """Result of reading a section: either the section or a fallback message.

    Attributes:
        section: The extracted section, or ``None`` when it could not be read.
        error: Short user-facing explanation when :attr:`section` is ``None``.
    """

    section: GuideSection | None
    error: str = ""


def normalize_text(text: str) -> str:
    """Collapse whitespace and case-fold text for matching.

    Args:
        text: Visible paragraph or heading text.

    Returns:
        Single-spaced lowercase text.
    """
    return " ".join(text.split()).casefold()


def _paragraph_text(paragraph: ET.Element) -> str:
    """Return all visible text in *paragraph*."""
    return "".join(node.text or "" for node in paragraph.findall(".//w:t", _NS))


def _paragraph_style(paragraph: ET.Element) -> str:
    """Return the Word paragraph style name, or an empty string."""
    style = paragraph.find("./w:pPr/w:pStyle", _NS)
    if style is None:
        return ""
    return str(style.get(f"{{{_W_NS}}}val") or "")


def _heading_level(style: str) -> int | None:
    """Return 1–9 for a heading style, else ``None``."""
    match = _HEADING_STYLE.search(style)
    return int(match.group(1)) if match else None


def _is_list(paragraph: ET.Element, style: str) -> bool:
    """Return whether the paragraph is a bullet or numbered list item."""
    if style in {"ListBullet", "ListNumber"}:
        return True
    return paragraph.find("./w:pPr/w:numPr", _NS) is not None


def _has_figure(paragraph: ET.Element) -> bool:
    """Return whether the paragraph holds an image/drawing."""
    return (
        paragraph.find(".//w:drawing", _NS) is not None
        or paragraph.find(".//w:pict", _NS) is not None
    )


def _table_rows(table: ET.Element) -> tuple[str, ...]:
    """Return each table row as visible cells joined with `` | ``."""
    rows: list[str] = []
    for row in table.findall("./w:tr", _NS):
        cells: list[str] = []
        for cell in row.findall("./w:tc", _NS):
            parts = [
                _paragraph_text(paragraph).strip()
                for paragraph in cell.findall(".//w:p", _NS)
            ]
            cells.append(" ".join(part for part in parts if part))
        if any(cells):
            rows.append(" | ".join(cells))
    return tuple(rows)


def read_docx(path: Path, heading: str, anchor: str = "") -> SectionRead:
    """Read *heading* (and optional *anchor*) from a ``.docx`` file.

    Args:
        path: Path to the shipped ``.docx``.
        heading: Exact heading text to find.
        anchor: Optional visible leading text inside that section.

    Returns:
        A :class:`SectionRead`; missing files, bad archives, missing headings
        and missing anchors return a message instead of raising.
    """
    if not path.is_file():
        return SectionRead(
            None,
            f"The guide file could not be found:\n{path}\n\n"
            "Open the full guide to read this section.",
        )
    try:
        with zipfile.ZipFile(path) as archive:
            document = ET.fromstring(archive.read("word/document.xml"))
    except (OSError, zipfile.BadZipFile, KeyError, ET.ParseError) as exc:
        return SectionRead(
            None,
            f"The guide file could not be read:\n{path}\n\n{exc}\n\n"
            "Open the full guide to read this section.",
        )

    body = document.find("./w:body", _NS)
    if body is None:
        return SectionRead(
            None,
            f"The guide file has no document body:\n{path}\n\n"
            "Open the full guide to read this section.",
        )

    wanted = normalize_text(heading)
    started = False
    start_level = 0
    blocks: list[GuideBlock] = []
    matched_heading = heading
    for element in list(body):
        if element.tag != f"{{{_W_NS}}}p":
            if not started or element.tag != f"{{{_W_NS}}}tbl":
                continue
            for row in _table_rows(element):
                blocks.append(GuideBlock("table", row))
            continue

        style = _paragraph_style(element)
        level = _heading_level(style)
        text = _paragraph_text(element).strip()
        if level is not None:
            if started and level <= start_level:
                break
            if not started:
                if normalize_text(text) == wanted:
                    started = True
                    start_level = level
                    matched_heading = text
                continue
            if text:
                blocks.append(GuideBlock("heading", text))
            continue

        if not started:
            continue
        if not text:
            if _has_figure(element):
                blocks.append(GuideBlock("figure", "Figure in full guide"))
            continue
        kind = "bullet" if _is_list(element, style) else "paragraph"
        blocks.append(GuideBlock(kind, text))

    if not started:
        return SectionRead(
            None,
            f"The section '{heading}' was not found in\n{path.name}.\n\n"
            "Open the full guide to read this section.",
        )

    anchor_block: int | None = None
    anchor_found = True
    warning = ""
    if anchor:
        wanted_anchor = normalize_text(anchor)
        for index, block in enumerate(blocks):
            if normalize_text(block.text).startswith(wanted_anchor):
                anchor_block = index
                break
        if anchor_block is None:
            anchor_found = False
            warning = ANCHOR_MISSING_NOTE

    return SectionRead(
        GuideSection(
            guide_file=path.name,
            heading=matched_heading,
            level=start_level,
            blocks=tuple(blocks),
            anchor_found=anchor_found,
            anchor_warning=warning,
            anchor_block=anchor_block,
        )
    )


def read_target_section(target: GuideTarget) -> SectionRead:
    """Resolve *target*'s guide and read its section.

    Args:
        target: Registry target to read.

    Returns:
        A :class:`SectionRead`, never an exception.
    """
    path = platform_utils.resolve_guide_path(target.guide_file)
    if path is None:
        return SectionRead(
            None,
            f"The guide file could not be found:\n{target.guide_file}\n\n"
            "Open the full guide to read this section.",
        )
    return read_docx(path, target.heading, target.anchor)


def guide_title(guide_file: str) -> str:
    """Return a short tool title derived from a guide filename.

    Args:
        guide_file: Guide filename such as ``BPM_Analyzer_User_Guide.docx``.

    Returns:
        A readable title such as ``BPM Analyzer``.
    """
    stem = Path(guide_file).stem
    if stem.endswith("_User_Guide"):
        stem = stem[: -len("_User_Guide")]
    return stem.replace("_", " ").strip()


def display_text(result: SectionRead) -> tuple[str, tuple[int, int] | None]:
    """Build the reader text and the character span of the anchor block.

    Args:
        result: Result returned by :func:`read_docx` or :func:`read_target_section`.

    Returns:
        The full text and, when an anchor block exists, its character span.
    """
    if result.section is None:
        return result.error, None

    section = result.section
    parts: list[str] = [section.heading]
    if not section.anchor_found and section.anchor_warning:
        parts.append(f"Note: {section.anchor_warning}")

    for block in section.blocks:
        if block.kind == "heading":
            parts.append(block.text)
        elif block.kind == "bullet":
            parts.append(f"  \u2022 {block.text}")
        elif block.kind == "figure":
            parts.append(f"[{block.text}]")
        else:
            parts.append(block.text)

    text = "\n\n".join(parts)
    span: tuple[int, int] | None = None
    if section.anchor_block is not None and 0 <= section.anchor_block < len(
        section.blocks
    ):
        block = section.blocks[section.anchor_block]
        if block.kind == "bullet":
            needle = f"  \u2022 {block.text}"
        elif block.kind == "figure":
            needle = f"[{block.text}]"
        else:
            needle = block.text
        offset = text.find(needle, len(section.heading))
        if offset >= 0:
            span = (offset, offset + len(needle))
    return text, span


def open_full_guide(guide_file: str) -> None:
    """Open the full guide through the suite's one help opener.

    Args:
        guide_file: Shipped guide filename.
    """
    platform_utils.open_help(guide_file)


def open_glossary_guide() -> None:
    """Open the suite glossary through the shared help helper."""
    ui_helpers.open_help_guide(platform_utils.GLOSSARY_GUIDE, None)


class GuideSectionWindow:
    """Small read-only window that shows one guide section."""

    def __init__(self, parent: tk.Misc, target: GuideTarget) -> None:
        """Read *target* and build its window.

        Args:
            parent: Tk parent (the window the Guide link belongs to).
            target: Section target to display.
        """
        self.target = target
        self.result = read_target_section(target)
        self.window = tk.Toplevel(parent)
        self.window.title(f"{guide_title(target.guide_file)} \u2014 {target.heading}")
        self.window.geometry("780x620")
        self.window.minsize(520, 360)
        self.window.configure(bg=styles.BG_WHITE)
        self.window.bind("<Escape>", lambda _event: self.window.destroy())

        body = tk.Frame(self.window, bg=styles.BG_WHITE)
        body.pack(fill="both", expand=True, padx=12, pady=(12, 6))
        scroll = tk.Scrollbar(body, orient="vertical")
        self.text = tk.Text(
            body,
            wrap="word",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            selectbackground=styles.get_main(),
            selectforeground="#ffffff",
            font=styles.FONT_BODY,
            yscrollcommand=scroll.set,
            padx=8,
            pady=8,
        )
        scroll.config(command=self.text.yview)
        self.text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        body_text, span = display_text(self.result)
        self.text.insert("1.0", body_text)
        if span is not None:
            start = f"1.0 + {span[0]} chars"
            end = f"1.0 + {span[1]} chars"
            self.text.tag_add("anchor", start, end)
            self.text.tag_configure(
                "anchor",
                background=ANCHOR_BACKGROUND,
                foreground=ANCHOR_FOREGROUND,
            )
            self.text.tag_add("sel", start, end)
            self.text.see(start)
        self.text.configure(state=tk.DISABLED)

        buttons = tk.Frame(self.window, bg=styles.BG_WHITE)
        buttons.pack(fill="x", padx=12, pady=(0, 12))
        self.open_button = tk.Button(
            buttons,
            text="Open full guide",
            command=lambda: open_full_guide(self.target.guide_file),
            font=styles.FONT_BODY,
        )
        self.open_button.pack(side=tk.LEFT)
        self.glossary_button = tk.Button(
            buttons,
            text="Glossary",
            command=open_glossary_guide,
            font=styles.FONT_BODY,
        )
        self.glossary_button.pack(side=tk.LEFT, padx=(6, 0))
        self.close_button = tk.Button(
            buttons,
            text="Close",
            command=self.window.destroy,
            font=styles.FONT_BODY,
        )
        self.close_button.pack(side=tk.RIGHT)


def open_target(target_key: str, *, parent: tk.Misc) -> GuideSectionWindow:
    """Open the section named by *target_key*.

    Args:
        target_key: Stable registry key.
        parent: Tk parent window.

    Returns:
        The opened :class:`GuideSectionWindow`.
    """
    return GuideSectionWindow(parent, get_target(target_key))


def open_quick_help(
    parent: tk.Misc,
    *,
    title: str,
    guide_file: str,
    open_help: Callable[[], None],
    open_glossary: Callable[[], None],
) -> tk.Toplevel:
    """Show a compact section index for *guide_file*.

    Args:
        parent: Tk parent window.
        title: Window title prefix.
        guide_file: Shipped guide filename.
        open_help: Callback to open the full guide.
        open_glossary: Callback to open the suite glossary.

    Returns:
        The opened Quick Help window.
    """
    window = tk.Toplevel(parent)
    window.title(f"{title} - Quick Help")
    window.geometry("620x400")
    window.configure(bg=styles.BG_WHITE)
    body = tk.Frame(window, bg=styles.BG_WHITE)
    body.pack(fill="both", expand=True, padx=12, pady=12)
    for label, target_key in quick_help_targets(guide_file):
        GuideLink(
            body,
            target_key,
            text=label,
            bg=styles.BG_WHITE,
            font=styles.FONT_BODY,
        ).pack(anchor="w", pady=2)
    buttons = tk.Frame(window, bg=styles.BG_WHITE)
    buttons.pack(fill="x", padx=12, pady=(0, 12))
    tk.Button(
        buttons,
        text="Full guide",
        command=open_help,
        font=styles.FONT_BODY,
    ).pack(side=tk.LEFT)
    tk.Button(
        buttons,
        text="Glossary",
        command=open_glossary,
        font=styles.FONT_BODY,
    ).pack(side=tk.LEFT, padx=(6, 0))
    tk.Button(
        buttons,
        text="Close",
        command=window.destroy,
        font=styles.FONT_BODY,
    ).pack(side=tk.RIGHT)
    return window
