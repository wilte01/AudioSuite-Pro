"""Locks for the Channel Tools Setup tab Guide link (Phase 5).

Changed in 3.5.1: new file - locks the in-place rules Guide link and the
removed explanation (PLAN_2026-12-16_ui_explanations_to_guides.md).
"""

from __future__ import annotations

import sys
import tkinter as tk
from typing import Any

import pytest

from audio_suite_shared.ui_common import GuideLink
from channel_tools.app import ChannelToolsApp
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
    def test_in_place_rules_explanation_is_a_guide_link(
        self, app_root: tk.Toplevel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["channel_tools"])
        monkeypatch.setattr(
            "channel_tools.app.suite_config.load_last_directory", lambda: ""
        )
        ChannelToolsApp(app_root, operation="mono_mean", recursive=False)
        widgets = list(iter_widgets(app_root))
        links = [w for w in widgets if isinstance(w, GuideLink)]
        assert any(
            link.target_key == "channel_tools.setup.intro"
            and str(link.cget("text")) == "Guide: In-place rules"
            for link in links
        )
        texts = [str(w.cget("text")) for w in widgets if "text" in w.keys()]
        assert not any("rewritten in place through the shared" in t for t in texts)
