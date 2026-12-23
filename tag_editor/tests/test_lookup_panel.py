"""Tests for the Tag Editor Lookup panel (WP-8).

Changed in 3.8.0: new module — query prefill, candidate table, field ticks and
the apply callback, using a fake lookup function so no network is touched.
"""

from __future__ import annotations

import time
import tkinter as tk
from pathlib import Path

import pytest

from audio_suite_shared.metadata_providers import MetadataCandidate
from tag_editor.core.lookup import FileLookupResult, LookupQuery
from tag_editor.ui.lookup_panel import LookupPanel


def _candidate() -> MetadataCandidate:
    return MetadataCandidate(
        provider="musicbrainz",
        provider_id="mbid-1",
        score=0.9,
        artist="New Artist",
        title="New Album",
        album="New Album",
        year="1999",
        track_count=10,
        formats=("CD",),
        confidence=0.8,
        genres=("Rock",),
    )


@pytest.fixture
def panel(parent: tk.Frame) -> LookupPanel:
    applied: list[tuple[dict[str, str], MetadataCandidate]] = []
    result = FileLookupResult(
        path=Path("track.flac"),
        current={"artist": "Old Artist", "album": "Old Album", "year": "1990"},
        query=LookupQuery("Old Artist", "Old Title", "Old Album", "1990"),
        query_text="Old Artist Old Album",
        candidates=(_candidate(),),
        status="ok",
    )

    def fake_lookup(_path: Path, **_kwargs: object) -> FileLookupResult:
        return result

    panel = LookupPanel(
        parent,
        selected_path=Path("track.flac"),
        on_apply=lambda fields, candidate: applied.append((fields, candidate)),
        lookup_func=fake_lookup,
        token_caption=lambda: "No Discogs token configured.",
    )
    panel.applied = applied  # type: ignore[attr-defined]
    yield panel
    if panel.winfo_exists():
        panel.destroy()


def test_panel_prefills_query_from_file_tags(
    parent: tk.Frame, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_read(_path: Path) -> tuple[LookupQuery, dict[str, str | None]]:
        return (
            LookupQuery("Artist", "Title", "Album", "1999"),
            {"artist": "Artist", "title": "Title", "album": "Album", "year": "1999"},
        )

    monkeypatch.setattr("tag_editor.ui.lookup_panel.read_lookup_query", fake_read)
    panel = LookupPanel(
        parent,
        selected_path=Path("track.flac"),
        on_apply=lambda _fields, _candidate: None,
        lookup_func=lambda *_args, **_kwargs: FileLookupResult(
            Path("track.flac"), {}, LookupQuery(), ""
        ),
        token_caption=lambda: "No Discogs token configured.",
    )
    try:
        assert panel.artist_var.get() == "Artist"
        assert panel.title_var.get() == "Title"
        assert panel.album_var.get() == "Album"
        assert panel.year_var.get() == "1999"
        assert panel.query_var.get() == "Artist Album"
    finally:
        panel.destroy()


def test_background_search_renders_through_the_shared_pump(
    panel: LookupPanel,
) -> None:
    panel.start_search()
    deadline = time.monotonic() + 2.0
    while not panel.candidate_tree.get_children() and time.monotonic() < deadline:
        panel.update()
        time.sleep(0.01)
    assert panel.candidate_tree.get_children()
    assert not panel._searching


def test_search_renders_candidates_and_apply_passes_ticked_fields(
    panel: LookupPanel,
) -> None:
    result = panel.search_now()
    assert result is not None
    assert result.status == "ok"
    rows = panel.candidate_tree.get_children()
    assert len(rows) == 1
    assert panel.candidate_tree.item(rows[0], "values")[1] == "musicbrainz"
    # First candidate is auto-selected and its fields are ticked by default.
    assert panel.selected_fields() == {
        "artist": "New Artist",
        "album": "New Album",
        "year": "1999",
        "genre": "Rock",
    }
    panel._field_vars["year"].set(False)
    panel.apply_selected()
    applied = panel.applied  # type: ignore[attr-defined]
    assert len(applied) == 1
    fields, candidate = applied[0]
    assert fields == {"artist": "New Artist", "album": "New Album", "genre": "Rock"}
    assert candidate.provider_id == "mbid-1"


def test_ticking_nothing_warns_and_does_not_apply(
    panel: LookupPanel, monkeypatch: pytest.MonkeyPatch
) -> None:
    panel.search_now()
    for var in panel._field_vars.values():
        var.set(False)
    warnings: list[str] = []
    monkeypatch.setattr(
        "tag_editor.ui.lookup_panel.messagebox.showwarning",
        lambda _title, message, **_kwargs: warnings.append(message),
    )
    panel.apply_selected()
    assert panel.applied == []  # type: ignore[attr-defined]
    assert warnings and "Tick" in warnings[0]


def test_edited_query_fields_reach_the_lookup_and_update_query(
    parent: tk.Frame,
) -> None:
    captured: dict[str, object] = {}

    def fake_lookup(_path: Path, **kwargs: object) -> FileLookupResult:
        captured.update(kwargs)
        return FileLookupResult(
            path=Path("track.flac"),
            current={},
            query=LookupQuery(),
            query_text=str(kwargs.get("query", "")),
            status="no results",
        )

    panel = LookupPanel(
        parent,
        selected_path=Path("track.flac"),
        on_apply=lambda _fields, _candidate: None,
        lookup_func=fake_lookup,
        token_caption=lambda: "No Discogs token configured.",
    )
    try:
        panel.artist_var.set("Edited Artist")
        panel.album_var.set("Edited Album")
        panel.title_var.set("Track Title")
        panel.year_var.set("2001")
        panel.search_now()
        assert panel.query_var.get() == "Edited Artist Edited Album"
        assert captured["artist"] == "Edited Artist"
        assert captured["title"] == "Track Title"
        assert captured["album"] == "Edited Album"
        assert captured["year"] == "2001"
        assert captured["query"] == "Edited Artist Edited Album"

        panel.query_var.set("manual query")
        panel.search_now()
        assert captured["query"] == "manual query"
    finally:
        panel.destroy()


def test_failure_result_is_shown_in_status(panel: LookupPanel) -> None:
    failure = FileLookupResult(
        path=Path("track.flac"),
        current={},
        query=LookupQuery(),
        query_text="Artist Album",
        status="bad token",
        reason="Discogs rejected the token (HTTP 401).",
    )
    panel.search_now(result=failure)
    assert "bad token" in panel.status_var.get()
    assert "401" in panel.status_var.get()
    assert panel.candidate_tree.get_children() == ()


def test_token_is_saved_but_never_displayed(
    panel: LookupPanel, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved: list[str] = []
    monkeypatch.setattr(
        "tag_editor.ui.lookup_panel.simpledialog.askstring",
        lambda *_args, **_kwargs: "SECRET-TOKEN",
    )
    monkeypatch.setattr(
        "tag_editor.ui.lookup_panel.save_discogs_token",
        lambda token: saved.append(token),
    )
    panel._token_caption_func = lambda: (
        "Discogs token: stored (encrypted) in the suite config."
    )
    panel.set_discogs_token()
    assert saved == ["SECRET-TOKEN"]
    assert "SECRET-TOKEN" not in panel.token_var.get()
    assert "stored" in panel.token_var.get()
