"""
cd_ripper/ui/metadata_config_panel.py — Album metadata and track list editing.

Changed in 1.0.1: fixed type annotation from tk.Event[ttk.Treeview] to
tk.Event for Python 3.11 compatibility (Event is not subscriptable in 3.11).

Changed in 3.5.1: the Album Metadata area shows the disc number and total disc
count from the matched release (for example, Disc: 1 of 2).

Changed in 3.5.1: Phase 4 replaces the track editing hint with a Guide link to
Setup & Lookup > Track metadata.

Changed in 3.8.0: adds Discogs candidate search (shown, never auto-selected)
and remembers user-edited track fields so later metadata never overrides them
(WP-9); the track table shows five rows so every Setup setting fits the
shipped window. The Discogs row is labelled as the fallback, its hint says
to use it when MusicBrainz has no match, and a Discogs token button stores
the free API token the fallback needs through the shared Discogs token
window. When a Discogs search has no token, the panel opens that shared
window first and continues the search after the token is stored.
Changed in 3.8.0: the Discogs search runs on a daemon thread that posts its
result to the Tk thread through the shared event pump instead of calling
frame.after from the worker (D53); Search Discogs is disabled while a search
runs and a second search while busy is ignored.

Changed in 4.1.0: the track-list heading reads the shared label the Master
Driver card's track filter uses (W2-3).
"""

import tkinter as tk
from tkinter import ttk
from typing import Any

from audio_suite_shared import styles
from audio_suite_shared.discogs_token_window import (
    ensure_discogs_token,
    open_discogs_token_window,
)
from audio_suite_shared.ui_common import GuideLink
from cd_ripper.core import parameters
from cd_ripper.core.disc import format_duration

from .worker import PanelWorker


class MetadataConfigPanel:
    """Album metadata and track list sub-panel."""

    def __init__(self, parent: tk.Widget) -> None:
        self._tracks: list[dict[str, Any]] = []
        self.frame = tk.Frame(parent, bg=styles.BG_WHITE)
        self._worker = PanelWorker(self.frame, self._dispatch_discogs_message)
        self._build()

    # ── Build ─────────────────────────────────────────────────────────────────

    def _build(self) -> None:
        # Album metadata
        tk.Label(
            self.frame,
            text="Album Metadata:",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(anchor="w", pady=(8, 0))
        meta_frame = tk.Frame(self.frame, bg=styles.BG_WHITE)
        meta_frame.pack(fill="x", pady=3)
        meta_frame.columnconfigure(1, weight=1)

        self._album_var = tk.StringVar()
        self._artist_var = tk.StringVar()
        self._year_var = tk.StringVar()
        self._genre_var = tk.StringVar()
        self._disc_var = tk.StringVar()
        self._barcode_var = tk.StringVar()
        self._discogs_candidates: list[Any] = []
        self._discogs_query = ""

        for i, (label, var) in enumerate(
            [
                ("Album:", self._album_var),
                ("Album Artist:", self._artist_var),
                ("Year:", self._year_var),
                ("Genre:", self._genre_var),
            ]
        ):
            tk.Label(
                meta_frame,
                text=label,
                width=14,
                anchor="e",
                font=styles.FONT_BODY,
                fg=styles.FG_MAIN,
                bg=styles.BG_WHITE,
            ).grid(row=i, column=0, sticky="e", padx=(0, 6), pady=2)
            tk.Entry(
                meta_frame,
                textvariable=var,
                font=styles.FONT_BODY,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                insertbackground=styles.FG_MAIN,
            ).grid(row=i, column=1, sticky="ew", pady=2)

        tk.Label(
            meta_frame,
            text="Disc:",
            width=14,
            anchor="e",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).grid(row=4, column=0, sticky="e", padx=(0, 6), pady=2)
        self._disc_label = tk.Label(
            meta_frame,
            textvariable=self._disc_var,
            anchor="w",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        )
        self._disc_label.grid(row=4, column=1, sticky="w", pady=2)

        tk.Label(
            meta_frame,
            text="Barcode/Catalogue #:",
            width=18,
            anchor="e",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).grid(row=5, column=0, sticky="e", padx=(0, 6), pady=2)
        tk.Entry(
            meta_frame,
            textvariable=self._barcode_var,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        ).grid(row=5, column=1, sticky="ew", pady=2)

        tk.Button(
            meta_frame,
            text="Apply to all tracks",
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BUTTON,
            command=self.apply_album_to_tracks,
        ).grid(row=6, column=1, sticky="w", pady=(4, 0))

        discogs_row = tk.Frame(self.frame, bg=styles.BG_WHITE)
        discogs_row.pack(fill="x", pady=(8, 0))
        tk.Label(
            discogs_row,
            text="Discogs Fallback:",
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(side="left", padx=(0, 5))
        self._discogs_search_btn = tk.Button(
            discogs_row,
            text="Search Discogs",
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BUTTON,
            command=self.search_discogs,
        )
        self._discogs_search_btn.pack(side="left")
        self._discogs_combo = ttk.Combobox(
            discogs_row,
            state="readonly",
            font=styles.FONT_BODY,
            width=42,
        )
        self._discogs_combo.pack(side="left", fill="x", expand=True, padx=5)
        tk.Button(
            discogs_row,
            text="Use Discogs Release",
            bg=styles.get_main(),
            fg="white",
            font=styles.FONT_BUTTON,
            command=self.apply_selected_discogs,
        ).pack(side="left")
        discogs_footer = tk.Frame(self.frame, bg=styles.BG_WHITE)
        discogs_footer.pack(fill="x", pady=(2, 0))
        self._discogs_status = tk.Label(
            discogs_footer,
            text="No MusicBrainz match? Uses the album fields above.",
            font=styles.FONT_BODY_I,
            fg=styles.FG_SUB,
            bg=styles.BG_WHITE,
            anchor="w",
        )
        self._discogs_status.pack(side="left", fill="x", expand=True)
        self._discogs_token_btn = tk.Button(
            discogs_footer,
            text="Discogs token...",
            command=self.set_discogs_token,
            font=styles.FONT_CAPTION,
            bg=styles.BG_WHITE,
            fg=styles.LINK,
            activebackground=styles.BG_WHITE,
            activeforeground=styles.LINK,
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=1,
            highlightbackground=styles.BG_WHITE,
            highlightcolor=styles.LINK,
            padx=0,
            pady=0,
            cursor="hand2",
        )
        self._discogs_token_btn.pack(side="right")

        # Track list
        track_header = tk.Frame(self.frame, bg=styles.BG_WHITE)
        track_header.pack(fill="x", pady=(8, 0))
        tk.Label(
            track_header,
            text=parameters.TRACKS_LABEL,
            font=styles.FONT_BODY,
            fg=styles.FG_MAIN,
            bg=styles.BG_WHITE,
        ).pack(side="left")
        GuideLink(
            track_header,
            "cd_ripper.setup.tracks",
            text="Guide: Track metadata",
            bg=styles.BG_WHITE,
        ).pack(side="left", padx=(8, 0))
        tree_frame = tk.Frame(self.frame, bg=styles.BG_WHITE)
        tree_frame.pack(fill="x", pady=3)

        cols = ("#", "Title", "Artist", "Duration")
        self._tree = ttk.Treeview(
            tree_frame, columns=cols, show="headings", selectmode="extended", height=5
        )
        for col, w in zip(cols, [40, 260, 200, 65]):
            self._tree.heading(col, text=col)
            self._tree.column(col, width=w, minwidth=30)

        tvsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=tvsb.set)
        self._tree.pack(side="left", fill="x", expand=True)
        tvsb.pack(side="right", fill="y")
        self._tree.bind("<Double-1>", self._on_track_double_click)

    # ── Metadata helpers ──────────────────────────────────────────────────────

    def populate_album_fields(self, tracks: list[dict[str, Any]]) -> None:
        if not tracks:
            return
        t = tracks[0]
        self._album_var.set(t.get("album", ""))
        self._artist_var.set(t.get("album_artist") or t.get("artist", ""))
        self._year_var.set(t.get("year", ""))
        self._genre_var.set(t.get("genre", ""))
        disc_number = t.get("disc_number")
        disc_total = t.get("disc_total")
        if disc_number and disc_total:
            self._disc_var.set(f"{disc_number} of {disc_total}")
        else:
            self._disc_var.set("")

    def apply_album_to_tracks(self) -> None:
        album = self._album_var.get()
        artist = self._artist_var.get()
        year = self._year_var.get()
        genre = self._genre_var.get()
        for t in self._tracks:
            t.update({"album": album, "year": year, "genre": genre})
            if artist:
                t["artist"] = artist
                t["album_artist"] = artist
        self.populate_tracks(self._tracks)

    # ── Track list ────────────────────────────────────────────────────────────

    def populate_tracks(self, tracks: list[dict[str, Any]]) -> None:
        self._tracks = tracks
        for row in self._tree.get_children():
            self._tree.delete(row)
        for t in tracks:
            self._tree.insert(
                "",
                "end",
                iid=str(t["number"]),
                values=(
                    t["number"],
                    t.get("title", ""),
                    t.get("artist", ""),
                    format_duration(t.get("duration", 0)),
                ),
            )

    # ── Discogs candidate search ───────────────────────────────────────────────

    def set_discogs_token(self) -> None:
        """Open the shared Discogs token window (token is never shown)."""
        open_discogs_token_window(self.frame, on_change=self._on_discogs_token_changed)

    def _on_discogs_token_changed(self, message: str) -> None:
        """Show the shared window's stored or cleared result in the status line."""
        self._discogs_status.configure(text=message)

    def build_discogs_query(self) -> str:
        """Return barcode/catalogue number, or album artist and album title."""
        barcode = self._barcode_var.get().strip()
        if barcode:
            return barcode
        artist = self._artist_var.get().strip()
        title = self._album_var.get().strip()
        return " ".join(part for part in (artist, title) if part)

    def search_discogs(self) -> None:
        """Search Discogs through the shared WP-8 provider in a worker."""
        if self._worker.is_running:
            return
        query = self.build_discogs_query()
        if not query:
            self._discogs_status.configure(
                text="Enter Barcode/Catalogue #, or Album Artist and Album above."
            )
            return
        if not ensure_discogs_token(
            self.frame,
            on_change=self._on_discogs_token_changed,
            on_saved=self.search_discogs,
        ):
            self._discogs_status.configure(text="Discogs needs an API token first.")
            return
        self._discogs_query = query
        self._discogs_status.configure(text="Searching Discogs…")
        self._discogs_candidates = []
        self._discogs_combo["values"] = []
        self._discogs_combo.set("")
        self._discogs_search_btn.configure(state="disabled")
        self._worker.run(self._run_discogs_search, query)

    def _run_discogs_search(self, query: str) -> Any:
        from audio_suite_shared.metadata_providers import DiscogsClient

        return DiscogsClient().search(query)

    def _dispatch_discogs_message(self, item: tuple[Any, ...]) -> None:
        """Render the Discogs search outcome on the Tk thread."""
        kind, payload = item
        self._discogs_search_btn.configure(state="normal")
        if kind == "ok":
            self._on_discogs_result(payload)
            return
        self._show_discogs_message(str(payload))

    def _show_discogs_message(self, reason: str) -> None:
        """Show a search outcome that has no candidates in the row."""
        self._discogs_candidates = []
        self._discogs_combo["values"] = [reason]
        self._discogs_combo.set("")
        self._discogs_status.configure(text=reason)

    def _on_discogs_result(self, result: Any) -> None:
        candidates = list(result.candidates) if getattr(result, "ok", False) else []
        self._discogs_candidates = candidates
        if not candidates:
            reason = getattr(result, "reason", "") or "No Discogs candidates."
            self._show_discogs_message(reason)
            return
        labels = [self.discogs_candidate_label(c) for c in candidates]
        self._discogs_combo["values"] = labels
        # Never auto-select a candidate: the user must choose deliberately.
        self._discogs_combo.set("")
        self._discogs_status.configure(
            text=(
                f"{len(candidates)} candidates — choose one, then click "
                "Use Discogs Release."
            )
        )

    @staticmethod
    def discogs_candidate_label(candidate: Any) -> str:
        year = getattr(candidate, "year", "")
        suffix = f" ({year})" if year else ""
        artist = getattr(candidate, "artist", "")
        title = getattr(candidate, "title", "")
        return f"{artist} – {title}{suffix}"

    def apply_selected_discogs(self) -> None:
        """Fetch and apply the deliberately selected Discogs candidate."""
        index = self._discogs_combo.current()
        if index < 0 or index >= len(self._discogs_candidates):
            self._discogs_status.configure(
                text="Select a Discogs candidate first, then click Use Discogs Release."
            )
            return
        candidate = self._discogs_candidates[index]
        from audio_suite_shared.metadata_providers import DiscogsClient

        result = DiscogsClient().fetch_release(candidate.provider_id)
        self._apply_discogs_release(candidate, result)

    def _apply_discogs_release(self, candidate: Any, result: Any) -> None:
        if getattr(result, "status", "") != "ok":
            reason = getattr(result, "reason", "") or "Discogs fetch failed."
            self._discogs_status.configure(text=reason)
            return
        album = getattr(result, "title", "") or getattr(candidate, "album", "")
        artist = getattr(result, "artist", "") or getattr(candidate, "artist", "")
        year = getattr(result, "year", "") or getattr(candidate, "year", "")
        genres = getattr(result, "genres", ()) or ()
        if album:
            self._album_var.set(album)
        if artist:
            self._artist_var.set(artist)
        if year:
            self._year_var.set(year)
        if genres:
            self._genre_var.set(", ".join(genres))
        for track in self._tracks:
            edited = track.get("_user_edited_fields", [])
            number = int(track.get("number", 0))
            titles = getattr(result, "track_titles", ()) or ()
            if 1 <= number <= len(titles) and "title" not in edited:
                track["title"] = titles[number - 1]
            if album and "album" not in edited:
                track["album"] = album
            if artist and "artist" not in edited:
                track["artist"] = artist
            if artist and "album_artist" not in edited:
                track["album_artist"] = artist
            if year and "year" not in edited:
                track["year"] = year
            if genres and "genre" not in edited:
                track["genre"] = ", ".join(genres)
        self.populate_tracks(self._tracks)
        self._discogs_status.configure(
            text="Discogs release applied to Album Metadata and Tracks."
        )

    def _on_track_double_click(self, event: tk.Event) -> None:
        item = self._tree.identify_row(event.y)
        col = self._tree.identify_column(event.x)
        if not item or col not in ("#2", "#3"):
            return
        col_key = ["number", "title", "artist", "duration"][int(col[1:]) - 1]
        if col_key in ("number", "duration"):
            return
        num = int(item)
        track = next((t for t in self._tracks if t["number"] == num), None)
        if not track:
            return
        bbox = self._tree.bbox(item, col)
        if not bbox or isinstance(bbox, str):
            return
        x, y, w, h = bbox
        popup = tk.Entry(
            self._tree,
            font=styles.FONT_BODY,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
        )
        popup.insert(0, track.get(col_key, ""))
        popup.select_range(0, "end")
        popup.place(x=x, y=y, width=w, height=h)
        popup.focus_set()

        def save(_e: Any = None) -> None:
            track[col_key] = popup.get()
            edited = track.setdefault("_user_edited_fields", [])
            if col_key not in edited:
                edited.append(col_key)
            self.populate_tracks(self._tracks)
            popup.destroy()

        popup.bind("<Return>", save)
        popup.bind("<FocusOut>", save)
        popup.bind("<Escape>", lambda _: popup.destroy())
