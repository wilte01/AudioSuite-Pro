"""Locks for the Pitch / Time Setup tab Guide link (Phase 5).

Changed in 3.5.1: new file - locks the mode explanation Guide link and the
removed explanation (PLAN_2026-12-16_ui_explanations_to_guides.md).
"""

from __future__ import annotations

import sys
import tkinter as tk
from typing import Any

import pytest

from audio_suite_shared.ui_common import GuideLink
from pitch_time.app import PitchTimeApp
from tests.quick_help import iter_widgets
from tests.tk_cleanup import destroy_tk_tree


@pytest.fixture()
def app_root(root: tk.Tk) -> Any:
    top = tk.Toplevel(root)
    top.withdraw()
    try:
        yield top
    finally:
        destroy_tk_tree(top)


class TestGuideLinks:
    def test_mode_explanation_is_a_guide_link(
        self, app_root: tk.Toplevel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["pitch_time"])
        monkeypatch.setattr(
            "pitch_time.app.suite_config.load_last_directory", lambda: ""
        )
        PitchTimeApp(app_root)
        widgets = list(iter_widgets(app_root))
        links = [w for w in widgets if isinstance(w, GuideLink)]
        assert any(
            link.target_key == "pitch_time.overview_behaviour"
            and str(link.cget("text")) == "Guide: How it works"
            for link in links
        )
        texts = [str(w.cget("text")) for w in widgets if "text" in w.keys()]
        assert not any("Tempo keeps the pitch and changes" in t for t in texts)
