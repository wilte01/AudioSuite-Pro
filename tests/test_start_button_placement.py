"""Every program's launch button sits at the bottom of its Setup tab.

A Setup tab is read top to bottom: the source and run controls, then the
options, then the button that starts the run.  Three shapes are shipped and
each is covered here without building a window, so the lock reads every
program — including the ones with no Setup-tab test of their own.

* ``BaseSetupFrame`` adopters let the shared skeleton pack the button
  (``start_side`` defaults to ``"bottom"``).  A tool that passes another value
  puts the button above its options again; ``start_side=None`` did exactly
  that in the ASX Playlist Extractor and the Music Format Converter.
* Hand-built tabs (the six single-tab tools) pack their own ``start_btn``.  It
  must carry ``side=tk.BOTTOM``, so pack reserves the strip before the content
  and the button renders below it.
* A tab that groups its buttons in a row (the Audio Refinery's launch row, the
  CD Ripper's button row) packs the *row* to the bottom and its buttons
  left/right inside it; the row's side is what is checked then.

Changed in 3.3.0: new module.  The scan is AST-only, asserts it saw a non-empty
set of launch buttons and names every tool it expects, so a renamed variable
fails rather than silently passing over nothing.
Changed in 4.1.0: Album Art Sync's Setup tab moves onto ``BaseSetupFrame``, so
its hand-built entry leaves the list (plan W3-4).
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: Directories whose Python is not shipped UI (tests, tooling, build output).
EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "__pycache__",
    "documentation",
    "packaging",
    "tests",
    "utilities",
}

#: The shared skeleton's own pack call is the contract the adopters inherit:
#: it packs ``self.start_btn`` with the ``side`` the tool asked for.
SKELETON_MODULE = Path("audio_suite_shared/ui_common.py")

#: Every hand-built Setup tab, and the module that holds its launch button.
#: Rows that group a tool's launch buttons without naming one ``*start_btn``.
#: The row is the thing packed to the bottom, so it is what is locked.
EXPECTED_LAUNCH_ROWS = {
    Path("audio_refinery/ui/setup_tab.py"): "btn_frame",
    Path("cd_ripper/ui/rip_tab.py"): "btn_row",
    Path("file_reorganizer/app.py"): "btn_row",
    Path("library_stats/app.py"): "actions",
}

EXPECTED_HAND_BUILT = {
    Path("artwork_extractor/app.py"),
    Path("audio_joiner/app.py"),
    Path("channel_tools/app.py"),
    Path("cue_sheet/app.py"),
    Path("pitch_time/app.py"),
    Path("track_splitter/app.py"),
    Path("cd_ripper/ui/rip_tab.py"),
    Path("metadata_scrubber/ui/setup_tab.py"),
    Path("audio_refinery/ui/setup_tab.py"),
}


def _shipped_modules() -> list[Path]:
    """Return every first-party module the scan reads."""
    modules: list[Path] = []
    for path in sorted(ROOT.rglob("*.py")):
        relative = path.relative_to(ROOT)
        if EXCLUDED_DIRS & set(relative.parts):
            continue
        if relative == SKELETON_MODULE:
            continue
        modules.append(relative)
    return modules


def _render(node: ast.expr) -> str:
    """Render a receiver/parent expression the way the source spells it."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_render(node.value)}.{node.attr}"
    return ""


def _kwarg(call: ast.Call, name: str) -> ast.expr | None:
    for keyword in call.keywords:
        if keyword.arg == name:
            return keyword.value
    return None


def _side(call: ast.Call) -> str:
    """Return the ``side=`` of a pack call in lower case, or ``""``."""
    value = _kwarg(call, "side")
    if isinstance(value, ast.Attribute):
        return value.attr.lower()
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return value.value.lower()
    return ""


def _launch_buttons(tree: ast.Module) -> dict[str, str]:
    """Map each ``*start_btn`` assignment to the parent it is built into."""
    parents: dict[str, str] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target, value = node.targets[0], node.value
        if not isinstance(value, ast.Call) or not isinstance(value.func, ast.Attribute):
            continue
        if value.func.attr != "Button":
            continue
        name = _render(target)
        if not name.endswith("start_btn"):
            continue
        first = value.args[0] if value.args else _kwarg(value, "master")
        parents[name] = _render(first) if first is not None else ""
    return parents


def _pack_sides(tree: ast.Module) -> dict[str, str]:
    """Map each widget expression to the ``side`` it was packed with."""
    sides: dict[str, str] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not isinstance(node.func, ast.Attribute) or node.func.attr != "pack":
            continue
        sides[_render(node.func.value)] = _side(node)
    return sides


def _setup_tab_modules() -> list[Path]:
    """Return the modules that build a launch button by hand."""
    seen: list[Path] = []
    for relative in _shipped_modules():
        tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
        if _launch_buttons(tree):
            seen.append(relative)
    return seen


def test_the_scan_finds_every_hand_built_launch_button() -> None:
    """A renamed button must fail here, not pass over an empty scan."""
    found = set(_setup_tab_modules())
    assert found, "no launch button found; the scan is broken"
    missing = EXPECTED_HAND_BUILT - found
    assert not missing, f"launch buttons not seen: {sorted(map(str, missing))}"


class TestLaunchRowsPackToTheBottom:
    """A row grouping launch buttons (Preview / Execute, Scan Library...) is pinned."""

    def test_each_launch_row_is_bottom_packed(self) -> None:
        failures: list[str] = []
        for relative, row_name in EXPECTED_LAUNCH_ROWS.items():
            tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
            side = _pack_sides(tree).get(row_name, "")
            if side != "bottom":
                failures.append(f"{relative}: {row_name} packed side={side!r}")
        assert not failures, "launch rows not at the bottom:\n" + "\n".join(failures)


class TestHandBuiltTabsPackTheButtonToTheBottom:
    """A hand-built ``start_btn`` packs at, or inside a row packed at, the bottom."""

    def test_each_launch_button_resolves_to_the_bottom(self) -> None:
        failures: list[str] = []
        checked = 0
        for relative in _setup_tab_modules():
            tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
            sides = _pack_sides(tree)
            for name, parent in _launch_buttons(tree).items():
                checked += 1
                side = sides.get(name, "")
                if side == "bottom":
                    continue
                parent_side = sides.get(parent, "") if parent else ""
                if parent_side == "bottom":
                    continue
                failures.append(
                    f"{relative}: {name} packed side={side!r}, parent {parent!r} "
                    f"side={parent_side!r}"
                )
        assert checked >= len(EXPECTED_HAND_BUILT), (
            f"only {checked} launch buttons checked"
        )
        assert not failures, "launch buttons not at the bottom:\n" + "\n".join(failures)


class TestNoToolOverridesTheBottomSide:
    """A ``BaseSetupFrame`` adopter may not ask for another pack side."""

    def test_no_start_side_other_than_bottom(self) -> None:
        offenders: list[str] = []
        adopters = 0
        for relative in _shipped_modules():
            source = (ROOT / relative).read_text(encoding="utf-8")
            if "start_side=" not in source and "start_text=" not in source:
                continue
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                if _kwarg(node, "start_text") is not None:
                    adopters += 1
                side = _kwarg(node, "start_side")
                if side is None:
                    continue
                is_bottom = (
                    isinstance(side, ast.Constant) and str(side.value) == "bottom"
                )
                if not is_bottom:
                    offenders.append(f"{relative}: start_side={ast.dump(side)[:60]}")
        assert adopters >= 20, f"only {adopters} BaseSetupFrame adopters seen"
        assert not offenders, "non-bottom start_side:\n" + "\n".join(offenders)
