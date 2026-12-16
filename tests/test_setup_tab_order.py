"""Every Setup tab reads control strip, global options, settings, button.

A Setup tab is read top to bottom, and the suite gives every program the same
order: the run controls, the options every tab carries (the *Include
subfolders* switch, then the preset row), the tool's own settings, and the
launch button at the bottom.  A tool that renders its scope switch among its
own settings - or its preset row above the run controls - breaks that order for
one window only, which is exactly the drift this lock exists to stop.

Changed in 3.3.0: new module.
Changed in 3.5.1: the shared scope caption becomes a Guide link and the test
passes a registered recursive_target key (Phase 1).

Two shapes are covered without opening a window:

* the shared skeleton's pack order, built into the session's ``parent`` frame,
  for a tab that carries both global options;
* a sweep of the shipped modules, so no tool can put the scope switch back
  among its own settings (``add_recursive_row`` belongs to the shared stage) or
  define a ``_layout`` override that packs presets before the run controls.
"""

from __future__ import annotations

import ast
import tkinter as tk
from pathlib import Path
from unittest.mock import MagicMock

from audio_suite_shared.ui_common import BaseSetupFrame, GuideLink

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

#: The module that owns the shared stages; it is the one legal caller.
SKELETON_MODULE = Path("audio_suite_shared/ui_common.py")


def _shipped_modules() -> list[Path]:
    """Return every first-party module the sweeps read."""
    modules: list[Path] = []
    for path in sorted(ROOT.rglob("*.py")):
        relative = path.relative_to(ROOT)
        if EXCLUDED_DIRS & set(relative.parts):
            continue
        modules.append(relative)
    return modules


def _vars(parent: tk.Misc) -> dict[str, tk.Variable]:
    """Create the standard tk variables bound to *parent*."""
    return {
        "folder_path": tk.StringVar(master=parent),
        "run_mode": tk.StringVar(master=parent, value="Dry Run"),
        "auto_start": tk.BooleanVar(master=parent, value=False),
        "auto_end": tk.BooleanVar(master=parent, value=False),
        "scope": tk.BooleanVar(master=parent, value=False),
    }


def _build_tab(parent: tk.Misc, **overrides: object) -> BaseSetupFrame:
    """Build the shared skeleton with both global options into *parent*."""
    vars_ = _vars(parent)
    kwargs: dict[str, object] = {
        "title": "Test Tool",
        "start_text": "BEGIN TEST",
        "on_start": MagicMock(),
        "folder_path": vars_["folder_path"],
        "run_mode": vars_["run_mode"],
        "auto_start_var": vars_["auto_start"],
        "auto_end_var": vars_["auto_end"],
        "recursive_var": vars_["scope"],
        "recursive_target": "bpm_analyzer.setup.recursive",
        "preset_names": ["Preset A"],
        "on_save_preset": MagicMock(),
        "on_delete_preset": MagicMock(),
        "on_preset_selected": MagicMock(),
    }
    kwargs.update(overrides)
    return BaseSetupFrame(parent, **kwargs)  # type: ignore[arg-type]


def _scope_row(frame: BaseSetupFrame) -> tk.Widget:
    """Return the packed row that carries the *Include subfolders* switch."""
    rows = [
        child
        for child in frame.pack_slaves()
        if any(
            isinstance(grandchild, tk.Checkbutton)
            and str(grandchild.cget("text")) == "Include subfolders"
            for grandchild in child.winfo_children()
        )
    ]
    assert len(rows) == 1, f"expected one scope row, found {len(rows)}"
    return rows[0]


def _preset_row(frame: BaseSetupFrame) -> tk.Widget:
    """Return the packed row that carries the preset combobox."""
    combo = frame.preset_combo
    assert combo is not None
    return combo.master


class TestSharedSkeletonOrder:
    """The shared stages pack in the suite's order, top to bottom."""

    def test_globals_sit_between_the_controls_and_the_button(
        self, parent: tk.Frame
    ) -> None:
        frame = _build_tab(parent)
        panel = frame.controls_panel
        button = frame.start_btn
        assert panel is not None and button is not None

        slaves = frame.pack_slaves()
        order = [
            slaves.index(panel),
            slaves.index(_scope_row(frame)),
            slaves.index(_preset_row(frame)),
            slaves.index(button),
        ]
        assert order == sorted(order), f"pack order is {order}, not ascending"
        assert slaves[0] is not panel, "a title must still open the tab"

    def test_the_scope_switch_precedes_the_preset_row(self, parent: tk.Frame) -> None:
        frame = _build_tab(parent)
        slaves = frame.pack_slaves()
        assert slaves.index(_scope_row(frame)) < slaves.index(_preset_row(frame))

    def test_a_tab_without_a_scope_widget_still_shows_no_switch(
        self, parent: tk.Frame
    ) -> None:
        frame = _build_tab(parent, recursive_var=None)
        texts = [
            str(child.cget("text"))
            for row in frame.pack_slaves()
            for child in row.winfo_children()
            if isinstance(child, tk.Checkbutton)
        ]
        assert "Include subfolders" not in texts

    def test_the_caption_is_a_shared_guide_link(self, parent: tk.Frame) -> None:
        frame = _build_tab(parent)
        children = _scope_row(frame).winfo_children()
        labels = [
            str(child.cget("text")) for child in children if isinstance(child, tk.Label)
        ]
        assert "(off scans the selected folder only)" not in labels
        links = [child for child in children if isinstance(child, GuideLink)]
        assert len(links) == 1
        assert links[0].cget("text") == "Guide: Include Subfolders"
        assert links[0].target_key == "bpm_analyzer.setup.recursive"


class TestNoToolEmitsTheGlobalOptionsItself:
    """The scope switch and the preset row come from the shared stages."""

    def test_only_the_skeleton_calls_add_recursive_row(self) -> None:
        offenders: list[str] = []
        seen = 0
        for relative in _shipped_modules():
            if relative == SKELETON_MODULE:
                continue
            source = (ROOT / relative).read_text(encoding="utf-8")
            if "add_recursive_row(" in source:
                offenders.append(str(relative))
            if "recursive_var=" in source:
                seen += 1
        assert seen >= 10, f"only {seen} modules pass a scope variable; scan broken"
        assert not offenders, "scope switch rendered outside the shared stage:\n" + (
            "\n".join(offenders)
        )


class TestNoLayoutPutsPresetsAboveTheControls:
    """A ``_layout`` override may not reorder the global options backwards."""

    def test_every_override_keeps_the_controls_first(self) -> None:
        overrides = 0
        failures: list[str] = []
        for relative in _shipped_modules():
            tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.FunctionDef) or node.name != "_layout":
                    continue
                overrides += 1
                positions: dict[str, int] = {}
                for statement in ast.walk(node):
                    if not isinstance(statement, ast.Call):
                        continue
                    function = statement.func
                    if not isinstance(function, ast.Attribute):
                        continue
                    if function.attr in {
                        "_add_controls_panel",
                        "_add_global_options",
                        "_add_preset_row",
                    }:
                        positions.setdefault(function.attr, statement.lineno)
                controls = positions.get("_add_controls_panel")
                globals_ = min(
                    (
                        line
                        for name, line in positions.items()
                        if name in {"_add_global_options", "_add_preset_row"}
                    ),
                    default=None,
                )
                if controls is None or globals_ is None or globals_ >= controls:
                    continue
                failures.append(
                    f"{relative}: presets or globals packed before the control strip"
                )
        assert overrides >= 1, "no _layout override seen; the sweep is broken"
        assert not failures, "Setup tabs whose globals precede the controls:\n" + (
            "\n".join(failures)
        )
