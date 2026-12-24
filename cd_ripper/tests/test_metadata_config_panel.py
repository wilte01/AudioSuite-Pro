"""
Changed in 3.8.0: WP-9 CD Ripper archival tests/contracts.
Tests for cd_ripper.ui.metadata_config_panel — album metadata and track editing.

Real ``Toplevel`` off the shared hidden root for widget-level behaviour
(Treeview rows, bbox-driven double-click editor), per the AGENTS Tk-testing
rules; ``object.__new__`` + ``MagicMock`` for the early-return branches that
must not touch Tk at all.
Changed in 3.3.0: the window it builds is torn down through
``tests.tk_cleanup.destroy_tk_tree`` - one Tcl call instead of one per widget -
so suite teardown is shorter and nothing a test asserts changes.

Changed in 3.5.1: locks the read-only Disc field showing the matched release's
disc number and total disc count.

Changed in 3.5.1: Phase 4 locks the Track metadata Guide link and keeps the
Tracks label.

Changed in 3.8.0: the Discogs token tests now drive the shared Discogs token
window, and a Discogs search with no token opens that window first, then
continues after the token is stored. Changed in 3.8.0: the Discogs search
worker posts its result through the shared event pump, so the tests drive the
worker and its dispatch instead of frame.after (D53).
"""

from __future__ import annotations

import threading
import time
import tkinter as tk
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from audio_suite_shared.ui_common import GuideLink
from cd_ripper.ui.metadata_config_panel import MetadataConfigPanel
from tests.tk_cleanup import destroy_tk_tree


def _track(
    number: int, title: str = "", artist: str = "", duration: float = 0.0
) -> dict[str, Any]:
    return {
        "number": number,
        "title": title,
        "artist": artist,
        "album": "",
        "year": "",
        "genre": "",
        "duration": duration,
    }


@pytest.fixture()
def panel_root(root: tk.Tk) -> Any:
    top = tk.Toplevel(root)
    top.withdraw()
    try:
        yield top
    finally:
        destroy_tk_tree(top)


def _row_values(panel: MetadataConfigPanel, iid: str) -> tuple[str, ...]:
    values = panel._tree.item(iid, "values")
    return tuple(str(v) for v in values)


class TestConstruction:
    def test_frame_and_treeview_exist(self, panel_root: tk.Toplevel) -> None:
        panel = MetadataConfigPanel(panel_root)
        assert panel.frame is not None
        assert panel._tree.get_children() == ()

    def test_treeview_has_expected_columns(self, panel_root: tk.Toplevel) -> None:
        panel = MetadataConfigPanel(panel_root)
        assert panel._tree["columns"] == ("#", "Title", "Artist", "Duration")

    def test_track_hint_is_a_guide_link(self, panel_root: tk.Toplevel) -> None:
        panel = MetadataConfigPanel(panel_root)
        widgets: list[tk.Widget] = []

        def _walk(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                widgets.append(child)
                _walk(child)

        _walk(panel.frame)
        links = [w for w in widgets if isinstance(w, GuideLink)]
        assert any(
            link.target_key == "cd_ripper.setup.tracks"
            and str(link.cget("text")) == "Guide: Track metadata"
            for link in links
        )
        texts = [str(w.cget("text")) for w in widgets if "text" in w.keys()]
        assert "Tracks:" in texts
        assert not any("double-click Title or Artist" in text for text in texts)


class TestPopulateAlbumFields:
    def test_fields_take_values_from_first_track(self, panel_root: tk.Toplevel) -> None:
        panel = MetadataConfigPanel(panel_root)
        tracks = [
            {
                "number": 1,
                "title": "One",
                "artist": "Artist A",
                "album": "Album X",
                "year": "1999",
                "genre": "Rock",
                "duration": 10.0,
            },
            {
                "number": 2,
                "title": "Two",
                "artist": "Artist B",
                "album": "Album Y",
                "year": "2001",
                "genre": "Jazz",
                "duration": 20.0,
            },
        ]
        panel.populate_album_fields(tracks)
        assert panel._album_var.get() == "Album X"
        assert panel._artist_var.get() == "Artist A"
        assert panel._year_var.get() == "1999"
        assert panel._genre_var.get() == "Rock"

    def test_missing_keys_render_empty_strings(self, panel_root: tk.Toplevel) -> None:
        panel = MetadataConfigPanel(panel_root)
        panel.populate_album_fields([{"number": 1}])
        assert panel._album_var.get() == ""
        assert panel._artist_var.get() == ""
        assert panel._year_var.get() == ""
        assert panel._genre_var.get() == ""

    def test_empty_track_list_leaves_fields_untouched(
        self, panel_root: tk.Toplevel
    ) -> None:
        panel = MetadataConfigPanel(panel_root)
        panel._album_var.set("KeepMe")
        panel.populate_album_fields([])
        assert panel._album_var.get() == "KeepMe"

    def test_disc_number_and_total_are_shown(self, panel_root: tk.Toplevel) -> None:
        panel = MetadataConfigPanel(panel_root)
        panel.populate_album_fields([{"number": 1, "disc_number": 1, "disc_total": 2}])
        assert panel._disc_var.get() == "1 of 2"
        assert str(panel._disc_label.cget("textvariable")) == str(panel._disc_var)

    def test_disc_field_is_empty_without_disc_metadata(
        self, panel_root: tk.Toplevel
    ) -> None:
        panel = MetadataConfigPanel(panel_root)
        panel.populate_album_fields([{"number": 1}])
        assert panel._disc_var.get() == ""


class TestPopulateTracks:
    def test_rows_written_with_formatted_duration(
        self, panel_root: tk.Toplevel
    ) -> None:
        panel = MetadataConfigPanel(panel_root)
        tracks = [
            _track(1, "First", "Alpha", 125.0),
            _track(2, "Second", "Beta", 0.0),
        ]
        panel.populate_tracks(tracks)
        assert panel._tree.get_children() == ("1", "2")
        assert _row_values(panel, "1") == ("1", "First", "Alpha", "2:05")
        assert _row_values(panel, "2") == ("2", "Second", "Beta", "--:--")

    def test_second_populate_replaces_existing_rows(
        self, panel_root: tk.Toplevel
    ) -> None:
        panel = MetadataConfigPanel(panel_root)
        panel.populate_tracks([_track(1, "Old")])
        panel.populate_tracks([_track(7, "New")])
        assert panel._tree.get_children() == ("7",)


class TestApplyAlbumToTracks:
    def test_album_fields_written_into_every_track(
        self, panel_root: tk.Toplevel
    ) -> None:
        panel = MetadataConfigPanel(panel_root)
        tracks = [_track(1, "One"), _track(2, "Two", artist="Existing")]
        panel.populate_tracks(tracks)
        panel._album_var.set("Greatest Hits")
        panel._artist_var.set("Compilation Artist")
        panel._year_var.set("2020")
        panel._genre_var.set("Various")

        panel.apply_album_to_tracks()

        for t in tracks:
            assert t["album"] == "Greatest Hits"
            assert t["year"] == "2020"
            assert t["genre"] == "Various"
            assert t["artist"] == "Compilation Artist"
        assert _row_values(panel, "1")[1] == "One"
        assert _row_values(panel, "1")[2] == "Compilation Artist"

    def test_blank_artist_leaves_existing_artist_untouched(
        self, panel_root: tk.Toplevel
    ) -> None:
        panel = MetadataConfigPanel(panel_root)
        tracks = [_track(1, "One", artist="Keep Me")]
        panel.populate_tracks(tracks)
        panel._album_var.set("Album")
        panel._artist_var.set("")

        panel.apply_album_to_tracks()

        assert tracks[0]["artist"] == "Keep Me"
        assert _row_values(panel, "1")[2] == "Keep Me"


class TestTrackDoubleClick:
    """The double-click editor must open on Title/Artist and persist edits."""

    def _open_panel(self, root: tk.Tk) -> tuple[tk.Toplevel, MetadataConfigPanel]:
        top = tk.Toplevel(root)
        panel = MetadataConfigPanel(top)
        panel.frame.pack(fill="both", expand=True)
        panel.populate_tracks(
            [_track(1, "First", "Alpha", 125.0), _track(2, "Second", "Beta")]
        )
        # bbox() needs a mapped widget, and on Windows only the first
        # Toplevel of a session is activated automatically - without
        # focus_force() later windows refuse entry focus and the popup's
        # key bindings never fire.
        top.deiconify()
        top.focus_force()
        top.update()
        return top, panel

    def _popup_entries(self, panel: MetadataConfigPanel) -> list[tk.Entry]:
        return [w for w in panel._tree.winfo_children() if isinstance(w, tk.Entry)]

    def _click(self, panel: MetadataConfigPanel, iid: str, col: str) -> None:
        bbox = panel._tree.bbox(iid, col)
        assert bbox, f"tree cell {iid}/{col} not mapped - cannot drive a real click"
        x, y, w, h = bbox
        # Tk's identify_column window is offset a few pixels from bbox()'s
        # left edge, so click the cell centre where the two agree.
        panel._on_track_double_click(MagicMock(x=x + w // 2, y=y + h // 2))

    def test_title_edit_round_trips_into_track_and_row(self, root: tk.Tk) -> None:
        top, panel = self._open_panel(root)
        try:
            top.update_idletasks()
            self._click(panel, "1", "#2")
            popups = self._popup_entries(panel)
            assert len(popups) == 1
            popup = popups[0]
            assert popup.get() == "First"

            popup.delete(0, "end")
            popup.insert(0, "Renamed")
            # Tk routes key events through the focus widget; event_generate
            # is a no-op on the binding until focus is set and processed.
            popup.focus_set()
            top.update()
            popup.event_generate("<Return>")

            assert panel._tracks[0]["title"] == "Renamed"
            assert _row_values(panel, "1")[1] == "Renamed"
            assert self._popup_entries(panel) == []
        finally:
            destroy_tk_tree(top)

    def test_artist_edit_round_trips_into_track_and_row(self, root: tk.Tk) -> None:
        top, panel = self._open_panel(root)
        try:
            top.update_idletasks()
            self._click(panel, "2", "#3")
            popups = self._popup_entries(panel)
            assert len(popups) == 1
            popup = popups[0]
            assert popup.get() == "Beta"

            popup.delete(0, "end")
            popup.insert(0, "Gamma")
            popup.focus_set()
            top.update()
            popup.event_generate("<Return>")

            assert panel._tracks[1]["artist"] == "Gamma"
            assert _row_values(panel, "2")[2] == "Gamma"
        finally:
            destroy_tk_tree(top)

    def test_escape_discards_the_edit(self, root: tk.Tk) -> None:
        top, panel = self._open_panel(root)
        try:
            top.update_idletasks()
            self._click(panel, "1", "#2")
            popup = self._popup_entries(panel)[0]
            popup.delete(0, "end")
            popup.insert(0, "Doomed")
            popup.focus_set()
            top.update()
            popup.event_generate("<Escape>")

            assert panel._tracks[0]["title"] == "First"
            popup.update_idletasks()
            assert not popup.winfo_exists()
        finally:
            destroy_tk_tree(top)

    def test_non_editable_column_opens_no_editor(self, root: tk.Tk) -> None:
        top, panel = self._open_panel(root)
        try:
            top.update_idletasks()
            for col in ("#1", "#4"):
                self._click(panel, "1", col)
                assert self._popup_entries(panel) == []
        finally:
            destroy_tk_tree(top)

    @staticmethod
    def _shell_panel(tree: MagicMock) -> MetadataConfigPanel:
        panel = object.__new__(MetadataConfigPanel)
        panel._tree = tree
        panel._tracks = [_track(1, "First")]
        return panel

    def test_empty_row_hit_opens_no_editor(self) -> None:
        tree = MagicMock()
        tree.identify_row.return_value = ""
        panel = self._shell_panel(tree)
        panel._on_track_double_click(MagicMock(x=1, y=1))
        tree.identify_row.assert_called_once_with(1)
        # The empty-row check runs before the editor gate: bbox (which
        # guards Entry creation) is never reached and int("") never executes.
        tree.bbox.assert_not_called()

    def test_unknown_track_number_opens_no_editor(self) -> None:
        tree = MagicMock()
        tree.identify_row.return_value = "99"
        tree.identify_column.return_value = "#2"
        panel = self._shell_panel(tree)
        panel._on_track_double_click(MagicMock(x=1, y=1))
        tree.bbox.assert_not_called()

    def test_unmapped_cell_bbox_opens_no_editor(self) -> None:
        tree = MagicMock()
        tree.identify_row.return_value = "1"
        tree.identify_column.return_value = "#2"
        tree.bbox.return_value = ""
        panel = self._shell_panel(tree)
        panel._on_track_double_click(MagicMock(x=1, y=1))
        assert panel._tracks[0]["title"] == "First"


class TestDiscogsCandidates:
    """WP-9: Discogs search uses the WP-8 provider; candidates never auto-pick."""

    @staticmethod
    def _candidate(provider_id: str, artist: str, title: str, year: str = ""):
        candidate = MagicMock()
        candidate.provider_id = provider_id
        candidate.artist = artist
        candidate.title = title
        candidate.album = title
        candidate.year = year
        return candidate

    @staticmethod
    def _search_result(candidates):
        result = MagicMock()
        result.ok = True
        result.candidates = candidates
        result.reason = ""
        return result

    def test_result_populates_combo_without_selecting(self, panel_root) -> None:
        panel = MetadataConfigPanel(panel_root)
        candidates = [
            self._candidate("r-1", "Artist A", "Album A", "1999"),
            self._candidate("r-2", "Artist A", "Album A Deluxe", "2001"),
        ]
        panel._on_discogs_result(self._search_result(candidates))
        assert panel._discogs_combo["values"] == (
            "Artist A \u2013 Album A (1999)",
            "Artist A \u2013 Album A Deluxe (2001)",
        )
        assert panel._discogs_combo.get() == ""
        assert panel._discogs_combo.current() == -1
        assert panel._discogs_status.cget("text") == (
            "2 candidates — choose one, then click Use Discogs Release."
        )

    def test_query_prefers_barcode_over_artist_title(self, panel_root) -> None:
        panel = MetadataConfigPanel(panel_root)
        panel._artist_var.set("Artist")
        panel._album_var.set("Album")
        assert panel.build_discogs_query() == "Artist Album"
        panel._barcode_var.set("5012345678900")
        assert panel.build_discogs_query() == "5012345678900"

    def test_apply_selected_candidate_preserves_user_edited_title(
        self, panel_root
    ) -> None:
        panel = MetadataConfigPanel(panel_root)
        tracks = [
            _track(1, title="My Title", artist="Old Artist"),
            _track(2, title="Second", artist="Old Artist"),
        ]
        tracks[0]["album_artist"] = "Old Album Artist"
        tracks[1]["album_artist"] = "Old Album Artist"
        tracks[0]["_user_edited_fields"] = ["title"]
        panel.populate_tracks(tracks)
        candidate = self._candidate("r-1", "Artist A", "Album A", "1999")
        result = MagicMock()
        result.status = "ok"
        result.title = "Album A"
        result.artist = "Artist A"
        result.year = "1999"
        result.genres = ("Rock",)
        result.track_titles = ("Release Title One", "Release Title Two")
        panel._apply_discogs_release(candidate, result)
        assert tracks[0]["title"] == "My Title"
        assert tracks[0]["artist"] == "Artist A"
        assert tracks[0]["album_artist"] == "Artist A"
        assert tracks[0]["album"] == "Album A"
        assert tracks[1]["title"] == "Release Title Two"
        assert tracks[1]["album_artist"] == "Artist A"
        assert panel._discogs_status.cget("text") == (
            "Discogs release applied to Album Metadata and Tracks."
        )

    def test_apply_without_selection_does_not_fetch(self, panel_root) -> None:
        panel = MetadataConfigPanel(panel_root)
        with patch("audio_suite_shared.metadata_providers.DiscogsClient") as client_cls:
            panel.apply_selected_discogs()
        client_cls.assert_not_called()
        assert "Select a Discogs candidate" in panel._discogs_status.cget("text")

    def test_hint_explains_when_discogs_fallback_applies(self, panel_root) -> None:
        panel = MetadataConfigPanel(panel_root)
        assert panel._discogs_status.cget("text") == (
            "No MusicBrainz match? Uses the album fields above."
        )

    def test_empty_query_explains_what_to_enter(self, panel_root) -> None:
        panel = MetadataConfigPanel(panel_root)
        panel.search_discogs()
        assert panel._discogs_status.cget("text") == (
            "Enter Barcode/Catalogue #, or Album Artist and Album above."
        )

    def test_worker_search_returns_the_result_without_touching_the_widget(
        self, panel_root
    ) -> None:
        panel = MetadataConfigPanel(panel_root)
        result = self._search_result([])
        with (
            patch("audio_suite_shared.metadata_providers.DiscogsClient") as client_cls,
            patch.object(panel.frame, "after") as after,
        ):
            client_cls.return_value.search.return_value = result
            assert panel._run_discogs_search("Artist Album") is result
        client_cls.return_value.search.assert_called_once_with("Artist Album")
        after.assert_not_called()

    def test_dispatch_ok_renders_the_search_result(self, panel_root) -> None:
        panel = MetadataConfigPanel(panel_root)
        candidates = [self._candidate("r-1", "Artist A", "Album A", "1999")]
        panel._worker.post(("ok", self._search_result(candidates)))
        panel._worker._poll()
        assert panel._discogs_combo["values"] == ("Artist A \u2013 Album A (1999)",)
        assert panel._discogs_candidates == candidates

    def test_dispatch_error_is_shown_in_the_row(self, panel_root) -> None:
        panel = MetadataConfigPanel(panel_root)
        panel._worker.post(("error", "Discogs is unreachable"))
        panel._worker._poll()
        assert panel._discogs_candidates == []
        assert panel._discogs_combo["values"] == ("Discogs is unreachable",)
        assert panel._discogs_status.cget("text") == "Discogs is unreachable"

    def test_background_search_renders_through_the_shared_pump(
        self, panel_root
    ) -> None:
        panel = MetadataConfigPanel(panel_root)
        panel.frame.pack(fill="both", expand=True)
        panel._artist_var.set("Artist")
        panel._album_var.set("Album")
        candidates = [self._candidate("r-1", "Artist A", "Album A", "1999")]
        result = self._search_result(candidates)
        with (
            patch(
                "audio_suite_shared.discogs_token_window.load_discogs_token",
                lambda: "TEST-TOKEN",
            ),
            patch("audio_suite_shared.metadata_providers.DiscogsClient") as client_cls,
        ):
            client_cls.return_value.search.return_value = result
            panel.search_discogs()
            deadline = time.monotonic() + 2.0
            while not panel._discogs_combo["values"] and time.monotonic() < deadline:
                panel_root.update()
                time.sleep(0.01)
        assert panel._discogs_combo["values"] == ("Artist A \u2013 Album A (1999)",)
        assert panel._discogs_candidates == candidates
        assert str(panel._discogs_search_btn.cget("state")) == "normal"

    def test_search_while_busy_is_ignored_and_first_result_wins(
        self, panel_root
    ) -> None:
        panel = MetadataConfigPanel(panel_root)
        panel.frame.pack(fill="both", expand=True)
        panel._artist_var.set("Artist")
        panel._album_var.set("Album 1")
        candidates = [self._candidate("r-1", "Artist A", "Album A", "1999")]
        result = self._search_result(candidates)
        started = threading.Event()
        release = threading.Event()
        queries: list[str] = []

        def slow_search(query: str) -> Any:
            queries.append(query)
            started.set()
            release.wait(2.0)
            return result

        with (
            patch(
                "audio_suite_shared.discogs_token_window.load_discogs_token",
                lambda: "TEST-TOKEN",
            ),
            patch("audio_suite_shared.metadata_providers.DiscogsClient") as client_cls,
        ):
            client_cls.return_value.search.side_effect = slow_search
            panel.search_discogs()
            assert started.wait(2.0)
            assert str(panel._discogs_search_btn.cget("state")) == "disabled"
            panel._album_var.set("Album 2")
            panel.search_discogs()
            assert panel._discogs_query == "Artist Album 1"
            assert panel._discogs_status.cget("text") == "Searching Discogs…"
            assert queries == ["Artist Album 1"]
            release.set()
            deadline = time.monotonic() + 2.0
            while not panel._discogs_combo["values"] and time.monotonic() < deadline:
                panel_root.update()
                time.sleep(0.01)
        assert queries == ["Artist Album 1"]
        assert panel._discogs_candidates == candidates
        assert panel._discogs_combo["values"] == ("Artist A \u2013 Album A (1999)",)
        assert str(panel._discogs_search_btn.cget("state")) == "normal"

    def _token_dialog(self, panel: MetadataConfigPanel) -> tk.Toplevel:
        owner = panel.frame.winfo_toplevel()
        dialogs = [
            child
            for child in owner.winfo_children()
            if isinstance(child, tk.Toplevel) and child.title() == "Discogs API Token"
        ]
        assert dialogs, "shared Discogs token window did not open"
        return dialogs[-1]

    def test_token_button_saves_stripped_token_and_reports_it(self, panel_root) -> None:
        panel = MetadataConfigPanel(panel_root)
        saved: list[str] = []
        with patch(
            "audio_suite_shared.discogs_token_window.save_discogs_token",
            lambda token: saved.append(token),
        ):
            panel.set_discogs_token()
            dialog = self._token_dialog(panel)
            try:
                assert str(dialog.entry.cget("show")) == "*"
                dialog.entry.insert(0, "  TOKEN-XYZ  ")
                dialog.save_button.invoke()
            finally:
                if dialog.winfo_exists():
                    dialog.close()
        assert saved == ["TOKEN-XYZ"]
        assert panel._discogs_status.cget("text") == (
            "Discogs token stored (encrypted)."
        )

    def test_token_cancel_changes_nothing(self, panel_root) -> None:
        panel = MetadataConfigPanel(panel_root)
        before = panel._discogs_status.cget("text")
        saved: list[str] = []
        with patch(
            "audio_suite_shared.discogs_token_window.save_discogs_token",
            lambda token: saved.append(token),
        ):
            panel.set_discogs_token()
            dialog = self._token_dialog(panel)
            try:
                dialog.entry.insert(0, "TOKEN-XYZ")
                dialog.cancel_button.invoke()
            finally:
                if dialog.winfo_exists():
                    dialog.close()
        assert saved == []
        assert panel._discogs_status.cget("text") == before

    def test_clear_button_clears_and_reports_it(self, panel_root) -> None:
        panel = MetadataConfigPanel(panel_root)
        cleared: list[bool] = []
        with (
            patch(
                "audio_suite_shared.discogs_token_window.has_stored_discogs_token",
                lambda: True,
            ),
            patch(
                "audio_suite_shared.discogs_token_window.clear_discogs_token",
                lambda: cleared.append(True),
            ),
        ):
            panel.set_discogs_token()
            dialog = self._token_dialog(panel)
            try:
                dialog.clear_button.invoke()
            finally:
                if dialog.winfo_exists():
                    dialog.close()
        assert cleared == [True]
        assert panel._discogs_status.cget("text") == "Discogs token cleared."

    def test_search_without_token_opens_shared_window_and_retries_after_save(
        self, panel_root
    ) -> None:
        panel = MetadataConfigPanel(panel_root)
        panel._artist_var.set("Artist")
        panel._album_var.set("Album")
        token = {"value": ""}
        opened: list[Any] = []
        with (
            patch(
                "audio_suite_shared.discogs_token_window.load_discogs_token",
                lambda: token["value"],
            ),
            patch(
                "audio_suite_shared.discogs_token_window.open_discogs_token_window",
                lambda _parent, *, on_change=None: opened.append(on_change),
            ),
        ):
            panel.search_discogs()
            assert panel._discogs_status.cget("text") == (
                "Discogs needs an API token first."
            )
            assert len(opened) == 1 and callable(opened[0])
            token["value"] = "TOKEN-VALUE"
            with patch.object(panel._worker, "run") as runner:
                opened[0]("Discogs token stored (encrypted).")
            runner.assert_called_once_with(panel._run_discogs_search, "Artist Album")
            assert panel._discogs_status.cget("text") == "Searching Discogs…"
