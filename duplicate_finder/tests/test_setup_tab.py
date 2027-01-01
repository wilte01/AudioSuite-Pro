"""Tests for duplicate_finder.ui.setup_tab — the scrolling Setup tab (3.3.0).

Changed in 3.3.0: the comparison group and its trailing caption asked for
797 px of the 857 px the notebook gives a Setup tab at the shipped 850x950
window, so a shorter saved window clipped the start button.  These tests pin
that the tab now fits, that the settings live in the shared scrolling column,
and that the start button stays outside it.

Changed in 3.5.1: Phase 5 locks the threshold, exact-matching, quarantine and
safety Guide links.

Changed in 3.7.0: locks the dependency order through visible pack/grid layout
order - Exact matching above Similarity threshold, and On duplicate above the
quarantine folder it enables (D42).

Changed in 4.1.0: W4-8 removes the Comparison group heading, uses the shared
row builders and canonical labels on both surfaces, and keeps the settings in
the scrolling column.
"""

from __future__ import annotations

import tkinter as tk
from unittest.mock import MagicMock

from audio_suite_shared.suite_app import SuiteApp
from duplicate_finder.core.disposition import DEFAULT_DISPOSITION
from duplicate_finder.core.models import DEFAULT_THRESHOLD
from duplicate_finder.ui import setup_tab
from tests.layout_order import layout_texts
from tests.quick_help import guide_link_pairs, iter_widgets


def _build(parent: tk.Frame) -> dict[str, object]:
    """Build the tab into *parent*, as the window does."""
    return setup_tab.build(
        parent,
        folder_path=tk.StringVar(master=parent),
        run_mode=tk.StringVar(master=parent, value="Dry Run"),
        threshold=tk.DoubleVar(master=parent, value=DEFAULT_THRESHOLD),
        quarantine_dir=tk.StringVar(master=parent),
        disposition=tk.StringVar(master=parent, value=DEFAULT_DISPOSITION),
        exact_mode=tk.StringVar(master=parent, value="off"),
        auto_start_var=tk.BooleanVar(master=parent, value=False),
        auto_end_var=tk.BooleanVar(master=parent, value=False),
        clear_logs_var=tk.BooleanVar(master=parent, value=False),
        parallel_var=tk.BooleanVar(master=parent, value=False),
        on_browse=MagicMock(),
        on_browse_quarantine=MagicMock(),
        on_disposition_changed=MagicMock(),
        on_start=MagicMock(),
    )


class TestSetupScrolls:
    """The settings scroll so the tab fits the window it opens at (3.3.0)."""

    def test_the_tab_fits_the_default_window_height(self, parent: tk.Frame) -> None:
        widgets = _build(parent)
        frame = widgets["setup_frame"]
        assert isinstance(frame, tk.Frame)
        frame.update_idletasks()

        assert frame.winfo_reqheight() <= SuiteApp.window_size[1]
        assert frame.scrolled_body is not None

    def test_the_settings_are_inside_the_scrolling_column(
        self, parent: tk.Frame
    ) -> None:
        widgets = _build(parent)
        frame = widgets["setup_frame"]
        body = frame.scrolled_body  # type: ignore[union-attr]
        assert body is not None
        groups = {
            str(child.cget("text")).strip()
            for child in body.inner.winfo_children()
            if isinstance(child, tk.LabelFrame)
        }

        assert groups == set()
        texts = layout_texts(body.inner)
        assert "Comparison" not in texts
        assert "Similarity threshold:" in texts
        assert "Quarantine folder:" in texts

    def test_the_start_button_is_outside_the_scrolling_column(
        self, parent: tk.Frame
    ) -> None:
        widgets = _build(parent)
        frame = widgets["setup_frame"]
        start = widgets["start_btn"]
        body = frame.scrolled_body  # type: ignore[union-attr]
        assert isinstance(frame, tk.Frame)
        assert isinstance(start, tk.Button)
        assert body is not None
        assert start.master is frame
        assert frame.pack_slaves().index(start) < frame.pack_slaves().index(body)


class TestGuideLinks:
    """The Setup explanations are single-line Guide links (Phase 5)."""

    def test_explanations_are_guide_links(self, parent: tk.Frame) -> None:
        _build(parent)
        widgets = list(iter_widgets(parent))
        links = dict(guide_link_pairs(parent))
        assert links["duplicate_finder.setup.threshold"] == (
            "Guide: Similarity threshold"
        )
        assert links["duplicate_finder.setup.exact"] == "Guide: Exact matching"
        assert links["duplicate_finder.setup.quarantine"] == (
            "Guide: Quarantine folder"
        )
        assert links["duplicate_finder.safety"] == "Guide: Safety and Recovery"
        texts = [str(w.cget("text")) for w in widgets if "text" in w.keys()]
        assert not any("Lower is stricter" in text for text in texts)
        assert not any("off fingerprints only" in text for text in texts)
        assert not any("used only by Move to quarantine" in text for text in texts)
        assert not any("A dry run reports every duplicate" in text for text in texts)


class TestFieldOrder:
    """Each controlling field sits above the field whose use it decides (3.7.0)."""

    @staticmethod
    def _texts(parent: tk.Frame) -> list[str]:
        """Labels and checkbuttons in visible pack/grid layout order."""
        return layout_texts(parent)

    def test_exact_matching_precedes_similarity_threshold(
        self, parent: tk.Frame
    ) -> None:
        _build(parent)
        texts = self._texts(parent)
        assert texts.count("Exact matching:") == 1
        assert texts.count("Similarity threshold:") == 1
        assert texts.index("Exact matching:") < texts.index("Similarity threshold:")

    def test_disposition_precedes_quarantine_folder(self, parent: tk.Frame) -> None:
        _build(parent)
        texts = self._texts(parent)
        assert texts.count("On duplicate:") == 1
        assert texts.count("Quarantine folder:") == 1
        assert texts.index("On duplicate:") < texts.index("Quarantine folder:")
