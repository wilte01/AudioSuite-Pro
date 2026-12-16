"""Tests for audio_refinery.ui.results_tab.

Changed in 3.5.1: Phase 3 locks the album report header as a Guide link to the
Audio Refinery guide (PLAN_2026-12-16, Phase 3).
"""

from __future__ import annotations

import tkinter as tk

from audio_refinery.ui.results_tab import build_album_table
from audio_suite_shared.ui_common import GuideLink


class TestAlbumReport:
    """The album table keeps its rows and links its explanation to the guide."""

    def test_album_report_header_is_a_guide_link(self, parent: tk.Frame) -> None:
        built = build_album_table(parent)

        link = built["album_link"]
        assert isinstance(link, GuideLink)
        assert link.target_key == "audio_refinery.results.album"
        labels = [
            str(widget.cget("text"))
            for widget in built["album_frame"].winfo_children()
            if isinstance(widget, tk.Label)
        ]
        assert not any("Album report" in text for text in labels)
