"""tests/test_config.py — W4-11 shared saved store locks.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-11).
"""

from __future__ import annotations

import json
from pathlib import Path

from audio_suite_shared import suite_config
from cue_sheet.core import parameters
from cue_sheet.utils import config as prefs


def test_an_empty_store_returns_the_spec_defaults() -> None:
    assert prefs.load_sheet_file() == ""
    assert prefs.load_album_title() == ""
    assert prefs.load_album_artist() == ""


def test_saved_values_land_in_the_shared_top_level_keys(
    isolated_preferences: Path,
) -> None:
    prefs.save_sheet_file("  D:/music/album.cue  ")
    prefs.save_album_title("  Greatest Hits  ")
    prefs.save_album_artist("  The Band  ")

    data = json.loads(isolated_preferences.read_text(encoding="utf-8"))
    assert data["cue_sheet_output"] == "D:/music/album.cue"
    assert data["cue_sheet_album_title"] == "Greatest Hits"
    assert data["cue_sheet_album_artist"] == "The Band"
    for key in (
        "cue_sheet_output",
        "cue_sheet_album_title",
        "cue_sheet_album_artist",
    ):
        assert key not in data.get("card_settings", {})
    assert prefs.load_sheet_file() == "D:/music/album.cue"
    assert prefs.load_album_title() == "Greatest Hits"
    assert prefs.load_album_artist() == "The Band"


def test_savers_normalize_bad_values(isolated_preferences: Path) -> None:
    prefs.save_sheet_file(123)
    prefs.save_album_title("  valid  ")
    prefs.save_album_title(None)
    prefs.save_album_artist("  Band  ")

    assert prefs.load_sheet_file() == ""
    assert prefs.load_album_title() == ""
    assert prefs.load_album_artist() == "Band"


def test_invalid_stored_values_fall_back_to_defaults(
    isolated_preferences: Path,
) -> None:
    isolated_preferences.write_text(
        json.dumps(
            {
                "cue_sheet_output": 42,
                "cue_sheet_album_title": ["not", "text"],
                "cue_sheet_album_artist": None,
            }
        ),
        encoding="utf-8",
    )
    suite_config._invalidate_cache()

    assert prefs.load_sheet_file() == ""
    assert prefs.load_album_title() == ""
    assert prefs.load_album_artist() == ""


def test_legacy_nested_card_values_are_read_until_a_shared_value_is_saved(
    isolated_preferences: Path,
) -> None:
    isolated_preferences.write_text(
        json.dumps(
            {
                "card_settings": {
                    "cue_sheet_output": "D:/legacy/album.cue",
                    "cue_sheet_album_title": "Legacy Album",
                    "cue_sheet_album_artist": "Legacy Artist",
                }
            }
        ),
        encoding="utf-8",
    )
    suite_config._invalidate_cache()

    assert prefs.load_sheet_file() == "D:/legacy/album.cue"
    assert prefs.load_album_title() == "Legacy Album"
    assert prefs.load_album_artist() == "Legacy Artist"

    prefs.save_album_title("New Album")
    assert prefs.load_sheet_file() == "D:/legacy/album.cue"
    assert prefs.load_album_title() == "New Album"
    assert prefs.load_album_artist() == "Legacy Artist"
    assert parameters.SHEET_FILE.saved_key not in json.loads(
        isolated_preferences.read_text(encoding="utf-8")
    )


def test_resolve_run_settings_uses_saved_values_for_omitted_options(
    isolated_preferences: Path,
) -> None:
    prefs.save_sheet_file("D:/saved/album.cue")
    prefs.save_album_title("Saved Album")
    prefs.save_album_artist("Saved Artist")

    values, problem = prefs.resolve_run_settings({}, set())
    assert problem == ""
    assert list(values) == ["sheet_file", "album_title", "album_artist"]
    assert values == {
        "sheet_file": "D:/saved/album.cue",
        "album_title": "Saved Album",
        "album_artist": "Saved Artist",
    }


def test_resolve_run_settings_uses_only_the_given_overrides(
    isolated_preferences: Path,
) -> None:
    prefs.save_sheet_file("D:/saved/album.cue")
    prefs.save_album_title("Saved Album")
    prefs.save_album_artist("Saved Artist")

    values, problem = prefs.resolve_run_settings(
        {"album_title": "  Run Album  ", "album_artist": ""},
        {"album_title", "album_artist"},
    )
    assert problem == ""
    assert values == {
        "sheet_file": "D:/saved/album.cue",
        "album_title": "Run Album",
        "album_artist": "",
    }
    assert prefs.load_album_title() == "Saved Album"
    assert prefs.load_album_artist() == "Saved Artist"
