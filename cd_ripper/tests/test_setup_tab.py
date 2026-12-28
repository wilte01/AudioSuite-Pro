"""Tests for cd_ripper.ui.setup_tab — the CLI pre-fill and the rip it configures.
Changed in 3.8.0: WP-9 CD Ripper archival tests/contracts; locks the Setup
workflow and dependency order through visible layout order.

Changed in 3.4.0: a Master Driver launch now carries the card's quality level
and verification mode into the rip. The test drives the real Setup tab through
``apply_cli_settings`` and ``_proceed``, and reads the state the rip consumes,
so a value the window merely displays cannot pass it.

Changed in 3.5.1: the Setup tab shows the read-only Disc number and total from
the matched release.

Changed in 3.5.1: Phase 4 locks the Setup & Lookup and C2 Guide links.

Changed in 4.1.0: locks run-only CLI pre-fill and suspended preference saves.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from typing import Any

import pytest

from audio_suite_shared.ui_common import GuideLink
from cd_ripper.core.disc import DiscInfo
from cd_ripper.core.ripper import get_quality_options
from cd_ripper.ui import setup_tab as setup_tab_module
from cd_ripper.ui.setup_tab import SetupTab
from tests.layout_order import layout_texts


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


def test_the_driver_read_mode_attempts_and_test_and_copy_reach_the_rip(
    parent: tk.Frame,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """WP-9: launcher read options and test-and-copy land in session state."""
    monkeypatch.setattr(setup_tab_module, "set_output_dir", lambda _path: None)
    state: dict[str, Any] = {"tracks": [{"number": 1}]}
    tab = SetupTab(parent, state, ready_cb=lambda: None)

    tab.apply_cli_settings(
        output_dir=str(tmp_path),
        format_label="FLAC",
        cue=False,
        read_mode="paranoid",
        read_attempts="6",
        test_and_copy=True,
    )
    tab._proceed()

    assert state["read_mode"] == "paranoid"
    assert state["read_attempts"] == 6
    assert state["test_and_copy"] is True


def test_below_minimum_read_attempts_falls_back_to_four(
    parent: tk.Frame,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(setup_tab_module, "set_output_dir", lambda _path: None)
    state: dict[str, Any] = {"tracks": [{"number": 1}]}
    tab = SetupTab(parent, state, ready_cb=lambda: None)
    tab.apply_cli_settings(
        output_dir=str(tmp_path),
        format_label="FLAC",
        cue=False,
        read_attempts="2",
    )
    tab._proceed()
    assert state["read_attempts"] == 4


def test_cdtext_only_read_populates_album_fields_and_summary(parent: tk.Frame) -> None:
    """WP-9: a CD-TEXT-only disc fills Album Metadata without MusicBrainz."""
    state: dict[str, Any] = {"tracks": []}
    tab = SetupTab(parent, state, ready_cb=lambda: None)
    info = DiscInfo()
    info.tracks = [
        {
            "number": 1,
            "title": "CD Title",
            "artist": "CD Track Artist",
            "album": "CD Album",
            "album_artist": "CD Album Artist",
            "year": "",
            "genre": "",
            "duration": 10.0,
        }
    ]
    info.cdtext_summary = "album='CD Album', tracks=1"
    tab._on_disc_read(info)
    assert tab._meta_panel._album_var.get() == "CD Album"
    assert tab._meta_panel._artist_var.get() == "CD Album Artist"
    assert state["cdtext_summary"] == "album='CD Album', tracks=1"


def test_multi_disc_read_shows_the_matching_disc_and_disc_number(
    parent: tk.Frame,
) -> None:
    """A disc 1 read shows disc 1 tracks and the Disc field's 1 of 2."""
    state: dict[str, Any] = {"tracks": []}
    tab = SetupTab(parent, state, ready_cb=lambda: None)
    tracks = [
        {
            "number": 1,
            "title": "Disc 1 Track 01",
            "artist": "Album Artist",
            "album": "Complete Edition",
            "year": "2025",
            "genre": "",
            "duration": 100.0,
            "disc_number": 1,
            "disc_total": 2,
        }
    ]
    info = DiscInfo()
    info.tracks = tracks
    info.release_info = {"title": "Complete Edition"}

    tab._on_disc_read(info)

    assert tab._meta_panel._disc_var.get() == "1 of 2"
    values = tab._meta_panel._tree.item("1", "values")
    assert str(values[1]) == "Disc 1 Track 01"


def test_setup_and_c2_guide_links_are_present(parent: tk.Frame) -> None:
    tab = SetupTab(parent, {"tracks": []}, ready_cb=lambda: None)
    widgets: list[tk.Widget] = []

    def _walk(widget: tk.Misc) -> None:
        for child in widget.winfo_children():
            widgets.append(child)
            _walk(child)

    _walk(tab.frame)
    links = [w for w in widgets if isinstance(w, GuideLink)]
    assert any(link.target_key == "cd_ripper.setup.lookup" for link in links)
    assert any(link.target_key == "cd_ripper.c2.diagnostic" for link in links)
    texts = [str(w.cget("text")) for w in widgets if "text" in w.keys()]
    assert not any("Administrator rights are required" in text for text in texts)


def test_setup_fields_follow_the_workflow_and_dependency_order(
    parent: tk.Frame,
) -> None:
    """D48: read, review, output, then verification and read options."""
    tab = SetupTab(parent, {"tracks": []}, ready_cb=lambda: None)
    texts = layout_texts(tab.frame, (tk.Label, tk.Checkbutton, tk.Button))
    markers = [
        "CD Drive:",
        "MusicBrainz Match (automatic, first choice):",
        "Album Metadata:",
        "Barcode/Catalogue #:",
        "Discogs Fallback:",
        "Search Discogs",
        "Use Discogs Release",
        "Tracks:",
        "Output Directory:",
        "Output Format:",
        "Quality:",
        "Write CUE sheet alongside ripped tracks",
        "Verify Rips:",
        "Test and copy (verify all tracks first)",
        "Read Mode:",
        "Read Attempts (Paranoid only):",
    ]
    positions = [texts.index(label) for label in markers]
    assert positions == sorted(positions)


def test_lookup_rows_state_when_to_use_each_source(parent: tk.Frame) -> None:
    """D48: MusicBrainz is the automatic first choice; Discogs is the fallback."""
    tab = SetupTab(parent, {"tracks": []}, ready_cb=lambda: None)
    texts = layout_texts(tab.frame, (tk.Label, tk.Button))
    assert "MusicBrainz Match (automatic, first choice):" in texts
    assert "Apply Match" in texts
    assert "Discogs Fallback:" in texts
    assert "Use Discogs Release" in texts
    assert "Discogs token..." in texts
    hint = str(tab._meta_panel._discogs_status.cget("text"))
    assert hint == "No MusicBrainz match? Uses the album fields above."


def test_cli_pre_fill_is_run_only_and_later_edits_save(
    parent: tk.Frame, tmp_path: Path
) -> None:
    """Launcher values reach the widgets without becoming saved preferences."""
    import audio_suite_shared.suite_config as suite_config
    from cd_ripper.core import cd_ripper_config

    cd_ripper_config.save_format("flac")
    cd_ripper_config.save_quality("Level 8 (max compression)")
    cd_ripper_config.save_cue(False)
    cd_ripper_config.save_verify("off")
    cd_ripper_config.save_read_mode("secure")
    cd_ripper_config.save_read_attempts("4")
    cd_ripper_config.save_test_and_copy(False)
    config_file = suite_config.CONFIG_PATH
    before = config_file.read_bytes()
    tab = SetupTab(parent, {"tracks": []}, ready_cb=lambda: None)

    tab.apply_cli_settings(
        output_dir=str(tmp_path),
        format_label="MP3",
        cue=True,
        quality="CBR 320 kbps",
        verify="accuraterip",
        read_mode="paranoid",
        read_attempts="6",
        test_and_copy=True,
    )

    assert tab._fmt_panel.out_var.get() == str(tmp_path)
    assert tab._fmt_panel.fmt_var.get() == "MP3"
    assert tab._fmt_panel.cue_var.get() is True
    assert config_file.read_bytes() == before
    assert cd_ripper_config.load_format() == "flac"
    assert cd_ripper_config.load_quality() == "Level 8 (max compression)"
    assert cd_ripper_config.load_cue() is False
    assert cd_ripper_config.get_output_dir() != str(tmp_path)

    tab._fmt_panel.cue_var.set(True)
    assert cd_ripper_config.load_cue() is True
