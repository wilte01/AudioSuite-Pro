"""Tests for cd_ripper.app — window construction, tab unlocking and wiring.

Changed in 1.2.0: covers the Results tab's re-rip callback reaching a real
re-rip of the flagged tracks (PLAN_feature_expansion.md D30).
Changed in 1.2.0: covers the run note a finished rip leaves for the Master
Driver batch report (the tracks that did not rip).
Changed in 3.3.0: the window it builds is torn down through
``tests.tk_cleanup.destroy_tk_tree`` - one Tcl call instead of one per widget -
so suite teardown is shorter and nothing a test asserts changes.

Changed in 3.5.1: locks the Quick Help button and its CD Ripper section index.
"""

import tkinter as tk
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from audio_suite_shared.run_outcome import read_outcome
from cd_ripper.app import DRIVER_TOOL_ID, CDRipperApp
from tests.tk_cleanup import destroy_tk_tree


def _walk(widget: tk.Misc):
    """Yield *widget* and every widget below it."""
    yield widget
    for child in widget.winfo_children():
        yield from _walk(child)


class TestAppConstructionAndTabFlowD3:
    """Stage 3 / D3 (audit A4): the full CD Ripper window builds; the two
    notebook-unlocking callbacks execute against the real tabs."""

    @staticmethod
    @pytest.fixture()
    def app_root(root: tk.Tk) -> Any:
        top = tk.Toplevel(root)
        top.withdraw()
        try:
            yield top
        finally:
            destroy_tk_tree(top)

    def test_window_builds_with_disabled_rip_and_results(self, app_root) -> None:
        app = CDRipperApp(app_root)
        assert str(app.notebook.tab(1, "state")) == "disabled"
        assert str(app.notebook.tab(2, "state")) == "disabled"
        assert app.state["tracks"] == []
        assert app.rip_tab is not None
        assert app.results_tab is not None

    def test_the_glossary_button_opens_the_glossary(
        self, app_root, monkeypatch
    ) -> None:
        """Changed in 3.4.0: this window has Help, so it has Glossary too."""
        from audio_suite_shared import platform_utils, ui_helpers

        CDRipperApp(app_root)
        buttons = {
            str(widget.cget("text")): widget
            for widget in _walk(app_root)
            if isinstance(widget, tk.Button)
        }
        assert "Glossary" in buttons, "the CD Ripper has no Glossary button"

        opened: list[tuple[str, object]] = []
        monkeypatch.setattr(
            ui_helpers,
            "open_help_guide",
            lambda name, path: opened.append((name, path)),
        )

        buttons["Glossary"].invoke()

        assert opened == [(platform_utils.GLOSSARY_GUIDE, None)]

    def test_quick_help_shows_cd_ripper_section_index(self, app_root) -> None:
        from audio_suite_shared.guide_links import GUIDE_TARGETS, quick_help_targets
        from audio_suite_shared.ui_common import GuideLink

        CDRipperApp(app_root)
        buttons = {
            str(widget.cget("text")): widget
            for widget in _walk(app_root)
            if isinstance(widget, tk.Button)
        }
        assert "Quick Help" in buttons, "the CD Ripper has no Quick Help button"

        before = set(app_root.winfo_children())
        buttons["Quick Help"].invoke()
        windows = [
            child
            for child in app_root.winfo_children()
            if child not in before and isinstance(child, tk.Toplevel)
        ]
        assert len(windows) == 1, "Quick Help did not open one window"
        window = windows[0]
        try:
            assert window.title() == "CD Ripper - Quick Help"
            expected = quick_help_targets(CDRipperApp.HELP_GUIDE)
            links = [w for w in _walk(window) if isinstance(w, GuideLink)]
            assert [(link.cget("text"), link.target_key) for link in links] == list(
                expected
            )
            assert all(link.target_key in GUIDE_TARGETS for link in links)
            labels = {
                str(child.cget("text"))
                for child in _walk(window)
                if isinstance(child, tk.Button)
            }
            assert {"Full guide", "Glossary", "Close"} <= labels
        finally:
            window.destroy()

    def test_ready_to_rip_unlocks_rip_tab(self, app_root) -> None:
        app = CDRipperApp(app_root)
        prepare = MagicMock()
        app.rip_tab.prepare = prepare  # type: ignore[method-assign]

        app._on_ready_to_rip()

        assert str(app.notebook.tab(1, "state")) == "normal"
        prepare.assert_called_once_with()

    def test_rip_complete_unlocks_results_tab(self, app_root) -> None:
        app = CDRipperApp(app_root)
        refresh = MagicMock()
        app.results_tab.refresh = refresh  # type: ignore[method-assign]
        assert str(app.notebook.tab(2, "state")) == "disabled"

        app._on_rip_complete()

        assert str(app.notebook.tab(2, "state")) == "normal"
        refresh.assert_called_once_with()


class TestRunNote:
    """A finished rip leaves the disc's outstanding work where a batch can see it."""

    @staticmethod
    @pytest.fixture()
    def app_root(root: tk.Tk) -> Any:
        top = tk.Toplevel(root)
        top.withdraw()
        try:
            yield top
        finally:
            destroy_tk_tree(top)

    @staticmethod
    def _results(*successes: bool) -> list[dict[str, Any]]:
        return [
            {
                "number": index + 1,
                "success": ok,
                "path": f"track{index + 1}.flac" if ok else "",
                "error": "" if ok else "Not accurate",
            }
            for index, ok in enumerate(successes)
        ]

    def test_failed_tracks_are_reported_with_the_disc_total(
        self, app_root: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setenv("AUDIOSUITE_LOG_DIR", str(tmp_path))
        app = CDRipperApp(app_root)
        app.results_tab.refresh = MagicMock()
        app.state["rip_results"] = self._results(True, False, False)

        app._on_rip_complete()

        assert read_outcome(DRIVER_TOOL_ID) == "2 of 3 tracks did not rip"

    def test_a_clean_disc_reports_nothing(
        self, app_root: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setenv("AUDIOSUITE_LOG_DIR", str(tmp_path))
        app = CDRipperApp(app_root)
        app.results_tab.refresh = MagicMock()
        app.state["rip_results"] = self._results(True, True)

        app._on_rip_complete()

        assert read_outcome(DRIVER_TOOL_ID) == ""

    def test_re_ripping_the_last_flagged_track_clears_the_note(
        self, app_root: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """The note describes the disc's *current* results, not a past session."""
        monkeypatch.setenv("AUDIOSUITE_LOG_DIR", str(tmp_path))
        app = CDRipperApp(app_root)
        app.results_tab.refresh = MagicMock()
        app.state["rip_results"] = self._results(True, False)
        app._on_rip_complete()
        assert read_outcome(DRIVER_TOOL_ID) == "1 of 2 tracks did not rip"

        # A re-rip replaces that track's row (see RipTab._record_result).
        app.state["rip_results"] = self._results(True, True)
        app._on_rip_complete()

        assert read_outcome(DRIVER_TOOL_ID) == ""


class TestReRipWiring:
    """D30: the Results tab's action reaches a real re-rip of those tracks."""

    @staticmethod
    @pytest.fixture()
    def app_root(root: tk.Tk) -> Any:
        top = tk.Toplevel(root)
        top.withdraw()
        try:
            yield top
        finally:
            destroy_tk_tree(top)

    def test_state_exposes_the_rerip_callback(self, app_root) -> None:
        app = CDRipperApp(app_root)
        assert callable(app.state["on_rerip"])

    def test_rerip_selects_the_rip_tab_and_passes_the_numbers(self, app_root) -> None:
        app = CDRipperApp(app_root)
        re_rip = MagicMock()
        app.rip_tab.re_rip = re_rip  # type: ignore[method-assign]
        assert str(app.notebook.tab(1, "state")) == "disabled"

        app.state["on_rerip"]([2, 4])

        assert str(app.notebook.tab(1, "state")) == "normal"
        assert app.notebook.index("current") == 1
        re_rip.assert_called_once_with([2, 4])
