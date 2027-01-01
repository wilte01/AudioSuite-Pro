"""tests/test_parameters.py — W4-11 shared parameter contract locks.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-11).
"""

from __future__ import annotations

from cue_sheet.core import parameters


def test_the_parameters_are_ordered_and_named_canonically() -> None:
    assert [spec.label for spec in parameters.PARAMETERS] == [
        "Sheet file (optional):",
        "Album title:",
        "Album artist:",
    ]
    assert [spec.kind for spec in parameters.PARAMETERS] == [
        "folder",
        "text",
        "text",
    ]
    assert [spec.default for spec in parameters.PARAMETERS] == [
        "",
        "",
        "",
    ]
    assert [spec.saved_key for spec in parameters.PARAMETERS] == [
        "cue_sheet_output",
        "cue_sheet_album_title",
        "cue_sheet_album_artist",
    ]
    assert parameters.DEFAULT_SHEET_NAME == "album.cue"


def test_state_and_window_variable_names_share_one_table() -> None:
    assert parameters.STATE_VARIABLES == {
        "sheet_file": "cue_sheet_output",
        "album_title": "cue_sheet_album_title",
        "album_artist": "cue_sheet_album_artist",
    }
    assert parameters.WINDOW_VARIABLES == {
        "sheet_file": "output_path",
        "album_title": "album_title",
        "album_artist": "album_artist",
    }
    assert parameters.EXTERNAL_CARD_SETTINGS == (
        "cue_sheet_output",
        "cue_sheet_album_title",
        "cue_sheet_album_artist",
    )
    assert parameters.CARD_SETTING_ALIASES == {
        "cue_sheet_output": "cue_sheet_output",
        "cue_sheet_album_title": "cue_sheet_album_title",
        "cue_sheet_album_artist": "cue_sheet_album_artist",
    }


def test_the_launcher_flag_names_come_from_the_specs() -> None:
    assert parameters.SHEET_FILE_FLAG == "--output"
    assert parameters.ALBUM_TITLE_FLAG == "--album-title"
    assert parameters.ALBUM_ARTIST_FLAG == "--album-artist"


def test_the_shared_sheet_file_dialog_contract() -> None:
    dialog = parameters.SHEET_FILE_DIALOG
    assert dialog.title == "Select CUE Sheet File"
    assert dialog.extension == ".cue"
    assert tuple(dialog.filetypes) == (
        ("CUE sheet", "*.cue"),
        ("All files", "*.*"),
    )


def test_stored_values_normalize_to_trimmed_text_or_empty() -> None:
    assert parameters.normalize_sheet_file("  D:/music/album.cue  ") == (
        "D:/music/album.cue"
    )
    assert parameters.normalize_sheet_file("   ") == ""
    assert parameters.normalize_sheet_file(123) == ""
    assert parameters.normalize_album_title("  Greatest Hits  ") == "Greatest Hits"
    assert parameters.normalize_album_title(None) == ""
    assert parameters.normalize_album_artist("  The Band  ") == "The Band"
    assert parameters.normalize_album_artist(["x"]) == ""
    assert parameters.normalize_value("sheet_file", " D:/x.cue ") == "D:/x.cue"
    assert parameters.normalize_value("album_title", " Album ") == "Album"
    assert parameters.normalize_value("album_artist", " Band ") == "Band"
