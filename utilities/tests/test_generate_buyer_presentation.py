"""Tests for ``utilities/generate_buyer_presentation.py``.

The buyer deck is a generated sales artefact.  These tests hold its 15-slide
structure, the Undo Tag Edits callouts and the ``--output`` CLI path so future
edits cannot silently drop the safety story or the reproducible build.

Changed in 3.6.0: new file - locks the generated 15-slide buyer deck, its Undo
callouts, CLI write path and measured figures against the tree and sale pack.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pytest
from pptx import Presentation

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from utilities import generate_buyer_presentation as gen  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
SALE_DIR = REPO_ROOT / "sale"

#: Figures quoted by earlier revisions; a sale source must not keep them.
SUPERSEDED_FIGURES = (
    "15,596",
    "15,599",
    "15,633",
    "15,636",
    "15,659",
    "175,709",
    "176,507",
    "225,735",
    "226,091",
    "226,825",
    "401,444",
    "401,800",
    "403,332",
    "12,523",
    "12,527",
    "12,550",
    "58,171",
    "58,183",
    "58,275",
    "5,735",
    "5,740",
    "7,299",
    "7,305",
    "10,036",
    "10,045",
    "258,071",
    "258,300",
    "752,708",
    "753,375",
    "1.29 : 1",
    "7,266",
    "~£401,000",
    "£258k / £401k",
    "£26k–£225k",
    "£26k–£226k",
    "£401k",
    "£258k",
    "£259k",
    "£402k",
    "£403k",
    "£753k",
    "£756k",
    "177k",
    "177,000",
    "850 commits",
    "852 commits",
    "87 days",
)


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


@dataclass(frozen=True)
class TreeFigures:
    """The measured tree counts the buyer deck and sale pack quote."""

    production_lines: int
    test_lines: int
    test_functions: int
    test_modules: int
    markdown_lines: int
    collected_tests: int


@dataclass(frozen=True)
class ReplacementFigures:
    """Replacement-cost arithmetic derived from production and test lines."""

    total_lines: int
    hours_low: int
    hours_central: int
    hours_high: int
    cost_low: int
    cost_central: int
    cost_high: int


def _k(value: int) -> str:
    """Round to the nearest thousand and render the short ``k`` form."""
    return f"{round(value, -3) // 1000}k"


def _replacement_values(figures: TreeFigures) -> ReplacementFigures:
    """Derive the replacement-cost table from the live line counts."""
    total = figures.production_lines + figures.test_lines
    return ReplacementFigures(
        total_lines=total,
        hours_low=round(total / 70),
        hours_central=round(total / 55),
        hours_high=round(total / 40),
        cost_low=round(total * 45 / 70),
        cost_central=total,
        cost_high=round(total * 75 / 40),
    )


def _tracked_files() -> list[str]:
    """Return existing tracked or unignored new paths under the repository root."""
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return [
        line.strip()
        for line in result.stdout.splitlines()
        if line.strip() and (REPO_ROOT / line.strip()).is_file()
    ]


def _line_count(paths: list[str]) -> int:
    """Return the newline count (``wc -l``) across *paths*."""
    return sum((REPO_ROOT / path).read_bytes().count(b"\n") for path in paths)


def _collected_tests() -> int:
    """Return the total bare-``pytest`` collection count for this tree.

    A child process reads the real config and marker deselection, so the
    figure stays the same when this test runs as part of a larger session or
    on its own.  Output goes to a file and the wait is bounded: a collection
    that wedges must fail with evidence, not hang the suite on a pipe.
    """
    environment = dict(os.environ)
    environment["PYTHONUTF8"] = "1"
    environment["PYTHONIOENCODING"] = "utf-8"
    environment.pop("PYTEST_CURRENT_TEST", None)
    with tempfile.TemporaryDirectory(prefix="deck_collect_") as scratch:
        log = Path(scratch) / "collect.log"
        with log.open("w", encoding="utf-8") as sink:
            try:
                result = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "pytest",
                        "--collect-only",
                        "-q",
                        "--no-cov",
                        "-p",
                        "no:cacheprovider",
                    ],
                    cwd=REPO_ROOT,
                    stdout=sink,
                    stderr=subprocess.STDOUT,
                    check=False,
                    env=environment,
                    timeout=300,
                )
            except subprocess.TimeoutExpired:
                pytest.fail("pytest collection did not finish within 300 s")
        output = log.read_text(encoding="utf-8", errors="replace")
    assert result.returncode == 0, (
        f"pytest collection failed ({result.returncode}):\n{output[-2000:]}"
    )
    match = re.search(r"(\d+)/(\d+) tests collected \((\d+) deselected\)", output)
    assert match is not None, (
        f"no collection summary in pytest output:\n{output[-1500:]}"
    )
    return int(match.group(2))


def _measure_tree() -> TreeFigures:
    """Measure the current tree with the sale pack's counting definitions."""
    tracked = _tracked_files()
    python = [path for path in tracked if path.endswith(".py")]
    test_files = [
        path for path in python if path.startswith("tests/") or "/tests/" in path
    ]
    production_files = [path for path in python if path not in test_files]
    test_functions = sum(
        (REPO_ROOT / path)
        .read_text(encoding="utf-8", errors="replace")
        .count("def test_")
        for path in test_files
    )
    return TreeFigures(
        production_lines=_line_count(production_files),
        test_lines=_line_count(test_files),
        test_functions=test_functions,
        test_modules=len(test_files),
        markdown_lines=_line_count([path for path in tracked if path.endswith(".md")]),
        collected_tests=_collected_tests(),
    )


@pytest.fixture(scope="module")
def figures() -> TreeFigures:
    """Measure the live tree once for this module."""
    return _measure_tree()


def _expected_replacement_range(figures: TreeFigures) -> str:
    """Build the deck's rounded replacement-cost range from the line counts."""
    rep = _replacement_values(figures)
    return (
        f"£{_k(rep.cost_low)} - {_k(rep.cost_high)} (central ~{_k(rep.cost_central)})"
    )


def _sale_requirements(figures: TreeFigures) -> dict[str, tuple[str, ...]]:
    """Return the derived strings each sale-pack Markdown source must contain."""
    rep = _replacement_values(figures)
    production = f"{figures.production_lines:,}"
    tests = f"{figures.test_lines:,}"
    total = f"{rep.total_lines:,}"
    functions = f"{figures.test_functions:,}"
    modules = f"{figures.test_modules:,}"
    collected = f"{figures.collected_tests:,}"
    markdown = f"{figures.markdown_lines:,}"
    ratio = f"{figures.test_lines / figures.production_lines:.2f} : 1"
    production_round = f"{round(figures.production_lines, -3):,}"
    production_short = _k(figures.production_lines)
    low_k = _k(rep.cost_low)
    high_k = _k(rep.cost_high)
    centre_k = _k(rep.cost_central)
    low_rounded = f"{round(rep.cost_low, -3):,}"
    centre_rounded = f"{round(rep.cost_central, -3):,}"
    high_rounded = f"{round(rep.cost_high, -3):,}"
    ten_low = _k(int(round(rep.cost_low * 0.10, -3)))
    thirty_high = _k(int(round(rep.cost_high * 0.30, -3)))
    return {
        "AudioSuite-Pro_Metrics_Sheet.md": (
            f"| Production Python | **{production} lines** |",
            f"| Test Python | **{tests} lines** |",
            f"| Test-to-production ratio | **{ratio}** |",
            f"| Test functions | **{functions}** |",
            f"| Test modules | **{modules}** |",
            f"| Tests collected by `pytest` | **{collected}** |",
            f"| Markdown documentation | **{markdown} lines** |",
        ),
        "AudioSuite-Pro_Valuation_Report.md": (
            f"| Production Python | {production} lines |",
            f"| Test Python | {tests} lines |",
            f"| Test functions | {functions} |",
            f"| Test modules | {modules} |",
            f"| Markdown documentation | {markdown} lines |",
            f"| Total Python delivered (prod + tests) | {total} | {total} | {total} |",
            f"| Engineering hours | {rep.hours_low:,} | {rep.hours_central:,} | "
            f"{rep.hours_high:,} |",
            f"| **Replacement cost** | **~£{rep.cost_low:,}** | "
            f"**~£{rep.cost_central:,}** | **~£{rep.cost_high:,}** |",
            f"**£{low_rounded} – £{high_rounded}**, central estimate "
            f"**~£{centre_rounded}**",
            f"{total} LOC ÷ 70/55/40 LOC-per-hour = {rep.hours_low:,} / "
            f"{rep.hours_central:,} /",
            f"{rep.hours_high:,} hours; × £45 / £55 / £75 = "
            f"£{rep.cost_low:,} / £{rep.cost_central:,} / £{rep.cost_high:,}. "
            "Rounded to",
            f"£{low_k} / £{centre_k} / £{high_k}.",
            f"£{ten_low}–£{thirty_high}",
            f"{rep.hours_central:,} hours",
            f"{collected} tests",
        ),
        "Term_Sheet.md": (
            f"**{production}** lines of production Python, **{tests}** lines of tests",
            f"**{collected}** tests",
            f"**{modules}** test files",
            f"**{markdown}** lines of Markdown",
        ),
        "Buyer_Outreach.md": (
            f"{production_round} lines of production Python with "
            f"{collected} automated tests",
            f"rebuild £{low_k}–£{high_k} (central ~£{centre_k})",
            f"{production_short} lines of Python,",
            f"{collected} tests",
        ),
        "Demo_Script.md": (
            f"suite with {collected}",
            f"{production_round} lines · {collected} tests",
        ),
        "README.md": (
            f"£{low_k}–£{high_k} (central ~£{centre_k}) — {total} lines of production",
        ),
    }


def _sale_pack_problems(figures: TreeFigures, sale_dir: Path) -> list[str]:
    """Return one problem per missing or stale figure in the sale sources."""
    problems: list[str] = []
    for name, tokens in _sale_requirements(figures).items():
        path = sale_dir / name
        if not path.is_file():
            problems.append(f"{name}: missing")
            continue
        text = path.read_text(encoding="utf-8")
        for token in tokens:
            if token not in text:
                problems.append(f"{name}: expected current figure {token!r}")
    for path in sorted(sale_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        for stale in SUPERSEDED_FIGURES:
            if stale in text:
                problems.append(f"{path.name}: superseded figure {stale!r}")
    return problems


def _built_deck_problems(sale_dir: Path) -> list[str]:
    """Return differences between the built sale deck and the generator."""
    path = sale_dir / "AudioSuite-Pro_Buyer_Presentation.pptx"
    if not path.is_file():
        return ["AudioSuite-Pro_Buyer_Presentation.pptx: missing"]
    built = _slide_texts(Presentation(path))
    generated = _slide_texts(gen.build_deck())
    if built == generated:
        return []
    if len(built) != len(generated):
        return [
            f"AudioSuite-Pro_Buyer_Presentation.pptx: {len(built)} slides, "
            f"expected {len(generated)}"
        ]
    return [
        f"AudioSuite-Pro_Buyer_Presentation.pptx: slide {index} differs from the "
        "generator; rebuild with utilities/rebuild_sale_pdfs.py --only deck"
        for index, (old, new) in enumerate(zip(built, generated), start=1)
        if old != new
    ]


def test_generator_measured_figures_match_the_tree(figures: TreeFigures) -> None:
    """The deck constants and rendered figures agree with the live tree."""
    assert gen.PRODUCTION_K == _k(figures.production_lines)
    assert gen.PRODUCTION_ROUND == f"{round(figures.production_lines, -3):,}"
    assert gen.TEST_COUNT == f"{figures.collected_tests:,}"
    assert gen.TEST_MODULES == f"{figures.test_modules:,}"
    assert gen.MARKDOWN_LINES == f"{round(figures.markdown_lines, -2):,}"
    assert gen.REPLACEMENT_RANGE == _expected_replacement_range(figures)
    source = Path(gen.__file__).read_text(encoding="utf-8")
    assert f"({figures.markdown_lines:,} exact at 3.6.0)" in source
    texts = _slide_texts(gen.build_deck())
    assert f"{_k(figures.test_lines)} lines of tests alongside" in texts[1]


def test_sale_pack_figures_match_the_tree(figures: TreeFigures) -> None:
    """When the ignored sale pack is present, every source carries the figures."""
    if not SALE_DIR.is_dir():
        return
    problems = _sale_pack_problems(figures, SALE_DIR)
    problems += _built_deck_problems(SALE_DIR)
    assert not problems, "the sale pack is stale:\n  " + "\n  ".join(problems)


def test_stale_sale_figures_are_reported(tmp_path: Path) -> None:
    """The sale check fails when a source keeps an old count."""
    figures = TreeFigures(
        production_lines=120_000,
        test_lines=80_000,
        test_functions=9_000,
        test_modules=250,
        markdown_lines=30_000,
        collected_tests=12_000,
    )
    sale = tmp_path / "sale"
    sale.mkdir()
    for name, tokens in _sale_requirements(figures).items():
        (sale / name).write_text("\n".join(tokens), encoding="utf-8")
    assert _sale_pack_problems(figures, sale) == []
    sheet = sale / "AudioSuite-Pro_Metrics_Sheet.md"
    good = sheet.read_text(encoding="utf-8")
    stale = good.replace("**12,000**", "**11,999**")
    sheet.write_text(stale, encoding="utf-8")
    problems = _sale_pack_problems(figures, sale)
    assert problems and "12,000" in problems[0]
    assert "AudioSuite-Pro_Metrics_Sheet.md" in problems[0]
    sheet.write_text(good, encoding="utf-8")
    readme = sale / "README.md"
    readme.write_text(
        readme.read_text(encoding="utf-8") + "\nEarlier: 15,633 tests\n",
        encoding="utf-8",
    )
    problems = _sale_pack_problems(figures, sale)
    assert any("README.md" in item and "15,633" in item for item in problems)
