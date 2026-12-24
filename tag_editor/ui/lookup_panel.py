"""lookup_panel.py — the Tag Editor's Lookup panel (WP-8).

The panel opens on the Tag Editor's selected row.  It prefills artist, title,
album and year from the file's tags, searches MusicBrainz, Discogs or both
through ``tag_editor.core.lookup``, lists the candidates with their source,
confidence and release details, and shows the chosen candidate's proposed
value beside the file's current value.  The user ticks the fields to use;
**Add to Tag Requests** sends those fields to the Tag Editor's pending Lookup
request, and the write happens only when the window's **EXECUTE TAG REQUESTS**
button runs it through the normal apply path.

The Discogs token can be stored (encrypted) through the shared Discogs token
window, which this panel opens from its button or when a Discogs-only search
has no token.  The token is never shown, logged or placed in a report; the
caption only names where it resolves from.

Changed in 3.8.0: new module — the Tag Editor Lookup panel for WP-8.  The
panel now uses the shared Discogs token window and opens it first when a
Discogs search has no token.

Changed in 3.8.0: the panel no longer starts a tag write itself.  Its button
reads **Add to Tag Requests**, and the window runs the ticked fields only when
**EXECUTE TAG REQUESTS** is clicked.
"""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any

from audio_suite_shared import styles
from audio_suite_shared.discogs_token_window import (
    ensure_discogs_token,
    open_discogs_token_window,
)
from audio_suite_shared.event_pump import pump_events
from audio_suite_shared.exceptions import AudioSuiteError, user_message_for
from audio_suite_shared.metadata_providers import (
    MetadataCandidate,
    describe_discogs_token,
)

from ..core.lookup import (
    FileLookupResult,
    LookupQuery,
    candidate_line,
    lookup_file,
    proposed_fields,
    read_lookup_query,
)

#: Provider labels in the combobox and the value each sends to the core.
PROVIDER_CHOICES: tuple[tuple[str, str], ...] = (
    ("Both", "both"),
    ("MusicBrainz", "musicbrainz"),
    ("Discogs", "discogs"),
)

SEARCH_DELAY_MS = 100

#: Status while the Discogs token window waits for a first-use token.
DISCOGS_FIRST_USE_MESSAGE = (
    "Discogs needs an API token first. Choose MusicBrainz to search without a token."
)


class LookupPanel(tk.Toplevel):
    """Metadata lookup panel for the Tag Editor.

    Args:
        parent: Parent window.
        selected_path: The selected grid row's file, used to prefill the query.
        on_apply: Callback ``(fields, candidate)`` the Add to Tag Requests
            button calls.
        lookup_func: Search function (tests inject a fake).
        token_caption: Caption function for the token status line.
    """

    def __init__(
        self,
        parent: tk.Misc,
        *,
        selected_path: Path,
        on_apply: Callable[[dict[str, str], MetadataCandidate], None],
        lookup_func: Callable[..., FileLookupResult] = lookup_file,
        token_caption: Callable[[], str] = describe_discogs_token,
    ) -> None:
        super().__init__(parent)
        self.title("Tag Editor — Metadata Lookup")
        self.configure(bg=styles.BG_WHITE)
        self._on_apply = on_apply
        self._lookup_func = lookup_func
        self._selected_path = selected_path
        self._results: queue.SimpleQueue[tuple[str, Any]] = queue.SimpleQueue()
        self._thread: threading.Thread | None = None
        self._active = True
        self._poll_id = ""
        self._searching = False
        self._candidates: tuple[MetadataCandidate, ...] = ()
        self._current: dict[str, str | None] = {}
        self._chosen: MetadataCandidate | None = None
        self._field_vars: dict[str, tk.BooleanVar] = {}
        self._token_caption_func = token_caption

        self._read_error = ""
        prefilled, current = self._read_file_query(selected_path)
        self._current = current
        self.artist_var = tk.StringVar(value=prefilled.artist)
        self.title_var = tk.StringVar(value=prefilled.title)
        self.album_var = tk.StringVar(value=prefilled.album)
        self.year_var = tk.StringVar(value=prefilled.year)
        self.query_var = tk.StringVar(value=prefilled.text)
        #: The query text the fields last derived; when the Query entry still
        #: equals it, editing Artist/Title/Album/Year updates the query too.
        self._derived_query = prefilled.text
        self.provider_var = tk.StringVar(value=PROVIDER_CHOICES[0][0])
        self.status_var = tk.StringVar(
            value=self._read_error or "Enter a query and click Search."
        )
        self.token_var = tk.StringVar(value=self._token_caption_func())

        self._build()
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def destroy(self) -> None:
        """Mark the panel closed so any pending poll stops."""
        self._active = False
        super().destroy()

    def _read_file_query(self, path: Path) -> tuple[LookupQuery, dict[str, str | None]]:
        """Read query tags and current values, falling back to blanks."""
        try:
            return read_lookup_query(path)
        except AudioSuiteError as exc:
            self._read_error = user_message_for(exc)
            return LookupQuery(), {}

    def _build(self) -> None:
        """Build the query, candidate and apply sections."""
        outer = tk.Frame(self, bg=styles.BG_WHITE, padx=10, pady=10)
        outer.pack(fill="both", expand=True)

        query_frame = tk.LabelFrame(
            outer,
            text="Search",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            padx=8,
            pady=8,
        )
        query_frame.pack(fill="x", pady=(0, 8))
        self._add_entry_row(query_frame, "Artist:", self.artist_var, 0)
        self._add_entry_row(query_frame, "Title:", self.title_var, 1)
        self._add_entry_row(query_frame, "Album:", self.album_var, 2)
        self._add_entry_row(query_frame, "Year:", self.year_var, 3)

        tk.Label(
            query_frame,
            text="Query:",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).grid(row=4, column=0, sticky="w", pady=2)
        self.query_entry = tk.Entry(
            query_frame,
            textvariable=self.query_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
            font=styles.FONT_BODY,
            relief=tk.SOLID,
            borderwidth=1,
            width=44,
        )
        self.query_entry.grid(row=4, column=1, sticky="ew", pady=2)

        controls = tk.Frame(query_frame, bg=styles.BG_WHITE)
        controls.grid(row=5, column=0, columnspan=3, sticky="w", pady=(6, 0))
        tk.Label(
            controls,
            text="Provider:",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).pack(side=tk.LEFT)
        self.provider_combo = ttk.Combobox(
            controls,
            textvariable=self.provider_var,
            values=[label for label, _value in PROVIDER_CHOICES],
            state="readonly",
            width=14,
        )
        self.provider_combo.pack(side=tk.LEFT, padx=(5, 10))
        self.search_button = ttk.Button(
            controls, text="Search", command=self.start_search
        )
        self.search_button.pack(side=tk.LEFT, padx=(0, 6))
        self.token_button = ttk.Button(
            controls, text="Discogs token...", command=self.set_discogs_token
        )
        self.token_button.pack(side=tk.LEFT)
        query_frame.columnconfigure(1, weight=1)

        tk.Label(
            outer,
            textvariable=self.status_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            font=styles.FONT_BODY,
            anchor="w",
            justify="left",
            wraplength=640,
        ).pack(fill="x", pady=(0, 4))
        tk.Label(
            outer,
            textvariable=self.token_var,
            bg=styles.BG_WHITE,
            fg=styles.FG_SUB,
            font=styles.FONT_CAPTION,
            anchor="w",
            justify="left",
            wraplength=640,
        ).pack(fill="x", pady=(0, 6))

        candidate_frame = tk.LabelFrame(
            outer,
            text="Candidates",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            padx=6,
            pady=6,
        )
        candidate_frame.pack(fill="both", expand=True, pady=(0, 6))
        columns = (
            "index",
            "source",
            "confidence",
            "artist",
            "album",
            "year",
            "tracks",
            "formats",
        )
        self.candidate_tree = ttk.Treeview(
            candidate_frame, columns=columns, show="headings", height=6
        )
        headings = {
            "index": "#",
            "source": "Source",
            "confidence": "Confidence",
            "artist": "Artist",
            "album": "Album",
            "year": "Year",
            "tracks": "Tracks",
            "formats": "Formats",
        }
        for column in columns:
            self.candidate_tree.heading(column, text=headings[column])
            width = (
                40 if column == "index" else 90 if column in ("year", "tracks") else 150
            )
            self.candidate_tree.column(column, width=width, stretch=True)
        self.candidate_tree.pack(fill="both", expand=True, side=tk.LEFT)
        scrollbar = ttk.Scrollbar(
            candidate_frame, orient=tk.VERTICAL, command=self.candidate_tree.yview
        )
        scrollbar.pack(side=tk.RIGHT, fill="y")
        self.candidate_tree.configure(yscrollcommand=scrollbar.set)
        self.candidate_tree.bind("<<TreeviewSelect>>", self._on_candidate_selected)

        self.fields_frame = tk.LabelFrame(
            outer,
            text="Fields for the tag request (tick the ones to use)",
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            padx=8,
            pady=8,
        )
        self.fields_frame.pack(fill="x", pady=(0, 6))
        self.apply_button = ttk.Button(
            outer, text="Add to Tag Requests", command=self.apply_selected
        )
        self.apply_button.pack(anchor="e")

    @staticmethod
    def _add_entry_row(
        parent: tk.Misc, label: str, variable: tk.StringVar, row: int
    ) -> None:
        """Add one labelled entry row to the query grid."""
        tk.Label(
            parent,
            text=label,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            font=styles.FONT_BODY,
        ).grid(row=row, column=0, sticky="w", pady=2)
        tk.Entry(
            parent,
            textvariable=variable,
            bg=styles.BG_WHITE,
            fg=styles.FG_MAIN,
            insertbackground=styles.FG_MAIN,
            font=styles.FONT_BODY,
            relief=tk.SOLID,
            borderwidth=1,
            width=40,
        ).grid(row=row, column=1, sticky="ew", pady=2)

    # ── Token handling ────────────────────────────────────────────────────────

    def set_discogs_token(self) -> None:
        """Open the shared Discogs token window (token is never shown again)."""
        open_discogs_token_window(self, on_change=self._on_discogs_token_changed)

    def _on_discogs_token_changed(self, message: str) -> None:
        """Refresh the token caption and show the shared window's result."""
        if not self._active:
            return
        self.token_var.set(self._token_caption_func())
        self.status_var.set(message)

    def _ensure_token_for_search(self, provider: str) -> bool:
        """Return True if *provider* can run, else open the shared token window.

        MusicBrainz needs no token.  Both or Discogs needs the key, so the
        window opens first and a saved token starts the waiting search again.
        """
        if provider == "musicbrainz":
            return True
        return ensure_discogs_token(
            self,
            on_change=self._on_discogs_token_changed,
            on_saved=self.start_search,
        )

    # ── Search ────────────────────────────────────────────────────────────────

    def _provider_name(self) -> str:
        """Return the provider key for the selected combobox label."""
        label = self.provider_var.get()
        for name, value in PROVIDER_CHOICES:
            if name == label:
                return value
        return "both"

    def _query_snapshot(self) -> tuple[str, LookupQuery]:
        """Read the query controls on the Tk thread.

        When the Query entry still holds the text derived from the fields, an
        edit to Artist, Title, Album or Year updates it; a manually typed
        Query stays an override.
        """
        prefilled = LookupQuery(
            artist=self.artist_var.get().strip(),
            title=self.title_var.get().strip(),
            album=self.album_var.get().strip(),
            year=self.year_var.get().strip(),
        )
        query_text = self.query_var.get().strip()
        if query_text == self._derived_query:
            query_text = prefilled.text
            self.query_var.set(query_text)
        self._derived_query = query_text
        return query_text, prefilled

    def start_search(self) -> None:
        """Start a background search and poll for its result on the Tk thread."""
        if self._searching:
            return
        provider = self._provider_name()
        if not self._ensure_token_for_search(provider):
            self.status_var.set(DISCOGS_FIRST_USE_MESSAGE)
            return
        query_text, prefilled = self._query_snapshot()
        self._searching = True
        self.search_button.config(state="disabled")
        self.status_var.set("Searching...")
        path = self._selected_path
        query_fields = prefilled.to_dict()

        def worker() -> None:
            try:
                result = self._lookup_func(
                    path,
                    providers=(provider,),
                    query=query_text or None,
                    **query_fields,
                )
                self._results.put(("result", result))
            except Exception as exc:  # noqa: BLE001 - shown in the panel
                self._results.put(("error", user_message_for(exc)))

        self._thread = threading.Thread(target=worker, daemon=True)
        self._thread.start()
        self._poll()

    def _poll(self) -> None:
        """Drain the search queue through the shared Tk event pump."""
        self._poll_id = pump_events(
            self,
            self._results,
            self._dispatch_ui_message,
            is_running=lambda: self._thread is not None and self._thread.is_alive(),
            next_tick=self._poll,
            is_active=lambda: self._active,
            poll_ms=SEARCH_DELAY_MS,
        )

    def _dispatch_ui_message(self, item: tuple[str, Any]) -> None:
        """Render one queued search result or error on the Tk thread."""
        kind, payload = item
        if kind == "result":
            self.search_now(result=payload)
            return
        self._searching = False
        self.search_button.config(state="normal")
        self.status_var.set(str(payload))
        if self._active:
            messagebox.showerror("Metadata Lookup", str(payload), parent=self)

    def search_now(
        self, *, result: FileLookupResult | None = None, provider: str | None = None
    ) -> FileLookupResult | None:
        """Run a search on this thread and render it (also used by tests).

        Args:
            result: Pre-computed result to render; when omitted the lookup
                function is called with the current controls.
            provider: Optional provider override for the direct call.

        Returns:
            The rendered :class:`FileLookupResult`.
        """
        if result is None:
            query_text, prefilled = self._query_snapshot()
            chosen_provider = provider or self._provider_name()
            if not self._ensure_token_for_search(chosen_provider):
                self.status_var.set(DISCOGS_FIRST_USE_MESSAGE)
                return None
            try:
                result = self._lookup_func(
                    self._selected_path,
                    providers=(chosen_provider,),
                    query=query_text or None,
                    **prefilled.to_dict(),
                )
            except Exception as exc:  # noqa: BLE001 - shown in the panel
                self._searching = False
                self.search_button.config(state="normal")
                self.status_var.set(user_message_for(exc))
                return None
        self._searching = False
        self.search_button.config(state="normal")
        self._render_result(result)
        return result

    def _render_result(self, result: FileLookupResult) -> None:
        """Fill the candidate table and status line from *result*."""
        self._current = result.current
        self._candidates = result.candidates
        self._chosen = None
        self._clear_fields()
        self.candidate_tree.delete(*self.candidate_tree.get_children())
        if result.ok:
            self.status_var.set(
                f"{len(result.candidates)} candidate(s) for {result.query_text!r}."
            )
        else:
            self.status_var.set(f"{result.status}: {result.reason}")
        for index, candidate in enumerate(result.candidates, start=1):
            self.candidate_tree.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    index,
                    candidate.provider,
                    f"{candidate.confidence:.2f}",
                    candidate.artist,
                    candidate.album or candidate.title,
                    candidate.year,
                    "" if candidate.track_count is None else candidate.track_count,
                    ", ".join(candidate.formats),
                ),
            )
        if result.candidates:
            first = "1"
            self.candidate_tree.selection_set(first)
            self.candidate_tree.focus(first)
            self._on_candidate_selected()

    def _on_candidate_selected(self, _event: object = None) -> None:
        """Show the selected candidate's proposed fields as checkboxes."""
        selection = self.candidate_tree.selection()
        if not selection:
            return
        try:
            index = int(selection[0])
        except ValueError:
            return
        if not (1 <= index <= len(self._candidates)):
            return
        self._chosen = self._candidates[index - 1]
        self._clear_fields()
        for name, proposed in proposed_fields(self._chosen, self._current).items():
            var = tk.BooleanVar(value=True)
            old = self._current.get(name)
            old_text = repr(old) if old is not None else "(empty)"
            tk.Checkbutton(
                self.fields_frame,
                text=f"{name}: {old_text} -> {proposed!r}",
                variable=var,
                bg=styles.BG_WHITE,
                fg=styles.FG_MAIN,
                activebackground=styles.BG_WHITE,
                selectcolor=styles.BG_WHITE,
                activeforeground=styles.FG_MAIN,
                font=styles.FONT_BODY,
                anchor="w",
            ).pack(anchor="w")
            self._field_vars[name] = var
        if not self._field_vars:
            tk.Label(
                self.fields_frame,
                text="This candidate proposes no editable fields.",
                bg=styles.BG_WHITE,
                fg=styles.FG_SUB,
                font=styles.FONT_BODY,
            ).pack(anchor="w")

    def _clear_fields(self) -> None:
        """Remove the proposed-field checkboxes."""
        for child in self.fields_frame.winfo_children():
            child.destroy()
        self._field_vars.clear()

    def selected_fields(self) -> dict[str, str]:
        """Return the ticked proposed fields for the chosen candidate."""
        if self._chosen is None:
            return {}
        proposed = proposed_fields(self._chosen, self._current)
        return {
            name: value
            for name, value in proposed.items()
            if name in self._field_vars and self._field_vars[name].get()
        }

    def apply_selected(self) -> None:
        """Send the ticked fields to the window's tag-request callback."""
        if self._chosen is None:
            messagebox.showwarning(
                "Metadata Lookup", "Select a candidate first.", parent=self
            )
            return
        fields = self.selected_fields()
        if not fields:
            messagebox.showwarning(
                "Metadata Lookup",
                "Tick at least one field to add to the tag requests.",
                parent=self,
            )
            return
        self._on_apply(fields, self._chosen)

    def candidate_description(self, index: int) -> str:
        """Return one candidate summary line (used by tests and callers)."""
        return candidate_line(index, self._candidates[index - 1])


__all__ = ["PROVIDER_CHOICES", "SEARCH_DELAY_MS", "LookupPanel"]
