"""Tests for asx_extractor.ui.rows shared preference traces.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-14).
The window and card trace the shared scope through one helper, and building a
second time does not stack duplicate preference traces.
"""

from __future__ import annotations

import json
import tkinter as tk
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest

import audio_suite_shared.suite_config as suite_config
from asx_extractor.ui import rows


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Keep every test away from the developer's suite config."""
    config_file = tmp_path / "audio_suite_config.json"
    monkeypatch.setattr(suite_config, "CONFIG_PATH", config_file)
    monkeypatch.setattr(
        suite_config, "_LOCK_PATH", config_file.with_suffix(".json.lock")
    )
    suite_config._invalidate_cache()
    yield config_file
    suite_config._invalidate_cache()


class TestPreferenceTraces:
    def test_a_user_edit_saves_the_scope_once(
        self, root: tk.Tk, isolated_config: Path
    ) -> None:
        owner = SimpleNamespace(recursive_var=tk.BooleanVar(master=root, value=False))
        rows.trace_window_preferences(owner)
        rows.trace_window_preferences(owner)

        owner.recursive_var.set(True)

        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["asx_recursive"] is True
        assert len(owner.recursive_var.trace_info()) == 1
