"""tests/test_rows.py — W4-11 shared CUE Sheet Generator control rows.

Changed in 4.1.0: new file (PLAN_2026-12-26_parameter_consistency.md W4-11).
"""

from __future__ import annotations

import inspect
import tkinter as tk
from pathlib import Path
from types import SimpleNamespace

import pytest

from audio_suite_shared.ui_rows import spec_text_row
from cue_sheet.core import parameters
from cue_sheet.ui import rows
from cue_sheet.utils import config as prefs


def test_the_caption_column_uses_the_shared_text_label_width() -> None:
    default_width = inspect.signature(spec_text_row).parameters["label_width"].default
    labels = [spec.label for spec in parameters.PARAMETERS]
    assert max(len(label) for label in labels) <= default_width


def test_sheet_file_row_uses_the_shared_label_and_dialog(
    parent: tk.Frame,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    calls: list[dict[str, object]] = []
    chosen = tmp_path / "picked.cue"
    monkeypatch.setattr(
        rows.filedialog,
        "asksaveasfilename",
        lambda **kwargs: calls.append(kwargs) or str(chosen),
    )
    frame = tk.Frame(parent)
    var = tk.StringVar(master=parent, value="")

    entry = rows.sheet_file_row(frame, var, folder=lambda: str(tmp_path))

    assert isinstance(entry, tk.Entry)
    label = entry.master.winfo_children()[0]  # type: ignore[union-attr]
    assert isinstance(label, tk.Label)
    assert str(label.cget("text")) == "Sheet file (optional):"
    default_width = inspect.signature(spec_text_row).parameters["label_width"].default
    assert int(label.cget("width")) == default_width
    button = next(
        child
        for child in entry.master.winfo_children()  # type: ignore[union-attr]
        if isinstance(child, tk.Button) and str(child.cget("text")) == "Browse"
    )
    button.invoke()

    dialog = parameters.SHEET_FILE_DIALOG
    assert calls[-1]["title"] == dialog.title
    assert calls[-1]["defaultextension"] == dialog.extension
    assert tuple(calls[-1]["filetypes"]) == tuple(dialog.filetypes)  # type: ignore[arg-type]
    assert calls[-1]["initialdir"] == str(tmp_path)
    assert calls[-1]["initialfile"] == parameters.DEFAULT_SHEET_NAME
    assert var.get() == str(chosen)

    var.set(str(tmp_path / "named.cue"))
    button.invoke()
    assert calls[-1]["initialdir"] == str(tmp_path)
    assert calls[-1]["initialfile"] == "named.cue"


def test_album_rows_use_the_shared_specs_and_caption_width(parent: tk.Frame) -> None:
    frame = tk.Frame(parent)
    variables = {
        "album_title": tk.StringVar(master=parent, value="Album"),
        "album_artist": tk.StringVar(master=parent, value="Artist"),
    }

    entries = rows.album_rows(frame, variables)

    assert list(entries) == ["album_title", "album_artist"]
    default_width = inspect.signature(spec_text_row).parameters["label_width"].default
    for key, spec in (
        ("album_title", parameters.ALBUM_TITLE),
        ("album_artist", parameters.ALBUM_ARTIST),
    ):
        entry = entries[key]
        assert isinstance(entry, tk.Entry)
        label = entry.master.winfo_children()[0]  # type: ignore[union-attr]
        assert isinstance(label, tk.Label)
        assert str(label.cget("text")) == spec.label
        assert int(label.cget("width")) == default_width
    variables["album_title"].set("Changed")
    assert entries["album_title"].get() == "Changed"


def test_the_window_tracer_saves_user_edits(parent: tk.Frame) -> None:
    state = SimpleNamespace(
        output_path=tk.StringVar(master=parent, value=""),
        album_title=tk.StringVar(master=parent, value=""),
        album_artist=tk.StringVar(master=parent, value=""),
    )

    rows.trace_window_preferences(state)
    rows.trace_window_preferences(state)
    state.output_path.set("  D:/user/album.cue  ")
    state.album_title.set("User Album")
    state.album_artist.set("User Artist")

    assert prefs.load_sheet_file() == "D:/user/album.cue"
    assert prefs.load_album_title() == "User Album"
    assert prefs.load_album_artist() == "User Artist"
    assert getattr(state, "_cue_sheet_preferences_traced", False) is True


def test_the_card_tracer_saves_user_edits(parent: tk.Frame) -> None:
    state = SimpleNamespace(
        cue_sheet_output=tk.StringVar(master=parent, value=""),
        cue_sheet_album_title=tk.StringVar(master=parent, value=""),
        cue_sheet_album_artist=tk.StringVar(master=parent, value=""),
    )

    rows.trace_card_preferences(state)
    rows.trace_card_preferences(state)
    state.cue_sheet_output.set("D:/card/album.cue")
    state.cue_sheet_album_title.set("Card Album")
    state.cue_sheet_album_artist.set("Card Artist")

    assert prefs.load_sheet_file() == "D:/card/album.cue"
    assert prefs.load_album_title() == "Card Album"
    assert prefs.load_album_artist() == "Card Artist"
    assert getattr(state, "_cue_sheet_preferences_traced", False) is True
