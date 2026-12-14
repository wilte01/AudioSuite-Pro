"""Tests for cd_ripper.ui.setup_tab — the CLI pre-fill and the rip it configures.

Changed in 3.3.1: a Master Driver launch now carries the card's quality level
and verification mode into the rip. The test drives the real Setup tab through
``apply_cli_settings`` and ``_proceed``, and reads the state the rip consumes,
so a value the window merely displays cannot pass it.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from typing import Any

import pytest

from cd_ripper.core.ripper import get_quality_options
from cd_ripper.ui import setup_tab as setup_tab_module
from cd_ripper.ui.setup_tab import SetupTab


def test_the_driver_quality_and_verify_reach_the_rip(
    parent: tk.Frame,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The rip uses the level and the mode the driver sent, not the defaults."""
    # The tab saves the chosen folder to the shared config; the test keeps that
    # write off the developer's config file.
    monkeypatch.setattr(setup_tab_module, "set_output_dir", lambda _path: None)
    state: dict[str, Any] = {"tracks": [{"number": 1}]}
    tab = SetupTab(parent, state, ready_cb=lambda: None)

    tab.apply_cli_settings(
        output_dir=str(tmp_path),
        format_label="MP3",
        cue=False,
        quality="CBR 320 kbps",
        verify="accuraterip",
    )
    tab._proceed()

    assert state["verify_mode"] == "accuraterip"
    assert state["quality_args"] == get_quality_options("MP3")["CBR 320 kbps"]
