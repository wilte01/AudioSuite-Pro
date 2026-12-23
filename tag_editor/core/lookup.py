"""lookup.py — online metadata lookup for the Tag Editor (WP-8).

The Tag Editor's Lookup panel and ``audiosuite tag-edit --lookup`` share this
module.  It reads the selected file's tags, asks the shared Discogs and
MusicBrainz providers for release candidates, and turns a chosen candidate
into validated :class:`FieldEdit` writes for the existing processor, so a
lookup apply joins the normal dry-run check and undo batch rather than growing
a second tag writer.

Proposed fields come from the candidate:

* ``title`` only when a provider supplied a track-level title (release search
  results deliberately do not overwrite a track title with the album name);
* ``artist``, ``album``, ``year`` and ``genre`` when the provider supplied
  them.

Query fields are prefilled from the file's existing artist, title, album and
year tags.  The query text is ``artist album`` when both are present, else
``artist title``, else the first non-empty value; a caller can override it.

Changed in 3.8.0: new module — the lookup core for WP-8.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import requests

from audio_suite_shared.metadata_providers import (
    PROVIDERS,
    SEARCH_LIMIT,
    MetadataCandidate,
    ProviderSearchResult,
    RateLimiter,
    describe_discogs_token,
    search_providers,
)
from audio_suite_shared.tag_helper import read_editable_tags

from .processor import EditResult, FieldEdit, TagEditorProcessor

#: Config keys read from the file to prefill a lookup.
_QUERY_TAG_FIELDS: tuple[str, ...] = ("artist", "title", "album", "year")

#: Proposed field order for one candidate.
_PROPOSED_FIELD_ORDER: tuple[str, ...] = (
    "title",
    "artist",
    "album",
    "album_artist",
    "year",
    "genre",
)


@dataclass(frozen=True)
class LookupQuery:
    """Query tags prefilled from one audio file.

    Attributes:
        artist: Existing artist tag, or ``""``.
        title: Existing title tag, or ``""``.
        album: Existing album tag, or ``""``.
        year: Existing four-digit year tag, or ``""``.
    """

    artist: str = ""
    title: str = ""
    album: str = ""
    year: str = ""

    @property
    def text(self) -> str:
        """Return the default free-text query for the providers."""
        if self.artist and self.album:
            return f"{self.artist} {self.album}"
        if self.artist and self.title:
            return f"{self.artist} {self.title}"
        return self.album or self.title or self.artist

    def to_dict(self) -> dict[str, str]:
        """Return the query fields as a plain dict."""
        return {
            "artist": self.artist,
            "title": self.title,
            "album": self.album,
            "year": self.year,
        }


@dataclass(frozen=True)
class FileLookupResult:
    """Outcome of looking up one file against the metadata providers.

    Attributes:
        path: The file whose tags prefilled the query.
        current: The file's current editable tags.
        query: Query fields prefilled from ``current``.
        query_text: The free-text query actually sent.
        provider_results: One result per requested provider, in order.
        candidates: Every provider candidate, best confidence first.
        status: Combined outcome: ``"ok"`` when candidates exist,
            ``"no results"`` when every provider had none, else the first
            named failure.
        reason: Human-readable explanation when ``status`` is not ``"ok"``.
    """

    path: Path
    current: dict[str, str | None]
    query: LookupQuery
    query_text: str
    provider_results: tuple[ProviderSearchResult, ...] = ()
    candidates: tuple[MetadataCandidate, ...] = ()
    status: str = "no results"
    reason: str = ""

    @property
    def ok(self) -> bool:
        """Whether the lookup returned at least one candidate."""
        return self.status == "ok"

    @property
    def fatal(self) -> bool:
        """Whether the outcome is a failure rather than an empty result."""
        return self.status not in ("ok", "no results")


def read_lookup_query(path: str | Path) -> tuple[LookupQuery, dict[str, str | None]]:
    """Read a file's editable tags and build its lookup query.

    Args:
        path: Audio file to read.

    Returns:
        ``(query, current_values)``; unreadable tags propagate as
        :class:`AudioSuiteError` for the caller to show.
    """
    current = read_editable_tags(str(path))
    query = LookupQuery(
        artist=(current.get("artist") or "").strip(),
        title=(current.get("title") or "").strip(),
        album=(current.get("album") or "").strip(),
        year=(current.get("year") or "").strip()[:4],
    )
    return query, current


def build_lookup_query(path: str | Path) -> LookupQuery:
    """Return the query fields prefilled from *path*'s tags."""
    query, _current = read_lookup_query(path)
    return query


def proposed_fields(
    candidate: MetadataCandidate,
    current: dict[str, str | None] | None = None,
) -> dict[str, str]:
    """Return the editor fields a candidate proposes, in display order.

    Args:
        candidate: The chosen metadata candidate.
        current: Current editable values (accepted for callers that want to
            compare; every supplied candidate field is returned so the table
            can show current beside proposed).

    Returns:
        Ordered mapping of editor field name to proposed value.  Empty when
        the candidate carries no usable fields.
    """
    del current  # reserved for future field-level filtering
    values: dict[str, str] = {}
    if candidate.track_title.strip():
        values["title"] = candidate.track_title.strip()
    if candidate.artist.strip():
        values["artist"] = candidate.artist.strip()
    album = (candidate.album or candidate.title).strip()
    if album:
        values["album"] = album
    if candidate.year.strip():
        values["year"] = candidate.year.strip()[:4]
    if candidate.genres:
        values["genre"] = " | ".join(
            genre.strip() for genre in candidate.genres if genre.strip()
        )
    return {
        name: values[name]
        for name in _PROPOSED_FIELD_ORDER
        if name in values and values[name]
    }


def lookup_file(
    path: str | Path,
    *,
    providers: Sequence[str] = PROVIDERS,
    query: str | None = None,
    artist: str | None = None,
    title: str | None = None,
    album: str | None = None,
    year: str | None = None,
    limit: int = SEARCH_LIMIT,
    token: str | None = None,
    session: requests.Session | None = None,
    rate_limiter: RateLimiter | None = None,
) -> FileLookupResult:
    """Look up one file's tags against the chosen metadata providers.

    Args:
        path: Audio file whose tags prefill the query.
        providers: Provider names, or ``"both"`` for all.
        query: Optional free-text query override; ``None`` uses the tags.
        artist, title, album, year: Optional edited query fields that override
            the file's tags (the Lookup panel passes its entries here).
        limit: Candidates per provider (one page).
        token: Optional Discogs token override (tests).
        session: Optional HTTP session (tests inject a fake).
        rate_limiter: Optional MusicBrainz limiter override (tests).

    Returns:
        A :class:`FileLookupResult`; provider failures are named in its
        ``status``/``reason`` and never raised.
    """
    file_path = Path(path)
    prefilled, current = read_lookup_query(file_path)
    effective = LookupQuery(
        artist=prefilled.artist if artist is None else artist.strip(),
        title=prefilled.title if title is None else title.strip(),
        album=prefilled.album if album is None else album.strip(),
        year=prefilled.year if year is None else year.strip()[:4],
    )
    query_text = (query or "").strip() or effective.text
    if not query_text:
        return FileLookupResult(
            path=file_path,
            current=current,
            query=effective,
            query_text="",
            status="no results",
            reason=(
                "The file has no artist, title or album tags to search with. "
                "Enter a query explicitly."
            ),
        )
    results = search_providers(
        query_text,
        providers,
        artist=effective.artist,
        title=effective.title,
        album=effective.album,
        year=effective.year,
        token=token,
        session=session,
        limit=limit,
        rate_limiter=rate_limiter,
    )
    merged: list[MetadataCandidate] = []
    for result in results:
        merged.extend(result.candidates)
    merged.sort(
        key=lambda candidate: (candidate.confidence, candidate.score), reverse=True
    )
    if merged:
        return FileLookupResult(
            path=file_path,
            current=current,
            query=effective,
            query_text=query_text,
            provider_results=results,
            candidates=tuple(merged),
            status="ok",
        )
    failures = [result for result in results if result.status != "no results"]
    if failures:
        first = failures[0]
        return FileLookupResult(
            path=file_path,
            current=current,
            query=effective,
            query_text=query_text,
            provider_results=results,
            status=first.status,
            reason=first.reason or "The metadata lookup failed.",
        )
    return FileLookupResult(
        path=file_path,
        current=current,
        query=effective,
        query_text=query_text,
        provider_results=results,
        status="no results",
        reason="No provider returned a release candidate.",
    )


def select_fields(
    candidate: MetadataCandidate,
    current: dict[str, str | None] | None,
    requested: Sequence[str] | None = None,
) -> dict[str, str]:
    """Return the candidate's proposed fields, optionally limited to *requested*.

    Args:
        candidate: The chosen candidate.
        current: Current editable values.
        requested: Canonical editor field names to keep; ``None`` keeps all.

    Returns:
        Selected field → proposed value, in proposed-field order.

    Raises:
        ValueError: If a requested name is not a proposed field.
    """
    proposed = proposed_fields(candidate, current)
    if requested is None:
        return proposed
    selected: dict[str, str] = {}
    missing: list[str] = []
    for name in requested:
        if name in proposed:
            selected[name] = proposed[name]
        else:
            missing.append(name)
    available = ", ".join(proposed) or "none"
    if missing:
        raise ValueError(
            f"Candidate does not propose field(s) {', '.join(missing)}; "
            f"proposed fields: {available}"
        )
    return selected


def apply_lookup_fields(
    paths: Sequence[str | Path],
    fields: dict[str, str],
    *,
    dry_run: bool = False,
    processor: TagEditorProcessor | None = None,
) -> list[EditResult]:
    """Apply chosen lookup fields through the Tag Editor processor.

    The writes go through :meth:`TagEditorProcessor.apply_edits`, so the
    values are validated first, a dry run writes nothing, and a live run is
    one tag-edit undo batch.

    Args:
        paths: Files to update.
        fields: Field → value chosen by the user.
        dry_run: Report planned changes without writing.
        processor: Optional processor instance (tests).

    Returns:
        One :class:`EditResult` per field edit, in file then field order.
    """
    edits = [
        FieldEdit(path=Path(path), field=field, value=value)
        for path in paths
        for field, value in fields.items()
    ]
    engine = processor if processor is not None else TagEditorProcessor()
    return engine.apply_edits(edits, dry_run=dry_run)


def candidate_line(index: int, candidate: MetadataCandidate) -> str:
    """Return one text line summarising a candidate for tables and reports."""
    album = candidate.album or candidate.title
    details: list[str] = []
    if candidate.year:
        details.append(candidate.year)
    if candidate.track_count is not None:
        details.append(f"{candidate.track_count} tracks")
    if candidate.formats:
        details.append(", ".join(candidate.formats))
    suffix = f" ({'; '.join(details)})" if details else ""
    return (
        f"[{index}] {candidate.provider} {candidate.provider_id} "
        f"confidence {candidate.confidence:.2f} score {candidate.score:.2f} "
        f"{candidate.artist} - {album}{suffix}"
    )


def candidate_field_lines(
    candidate: MetadataCandidate, current: dict[str, str | None]
) -> list[str]:
    """Return one ``field: current -> proposed`` line per proposed field."""
    lines: list[str] = []
    for name, proposed in proposed_fields(candidate, current).items():
        old = current.get(name)
        old_text = repr(old) if old is not None else "(empty)"
        lines.append(f"    {name}: {old_text} -> {proposed!r}")
    return lines


def lookup_token_caption() -> str:
    """Return the Discogs token caption for the Lookup panel."""
    return describe_discogs_token()


__all__ = [
    "FileLookupResult",
    "LookupQuery",
    "apply_lookup_fields",
    "build_lookup_query",
    "candidate_field_lines",
    "candidate_line",
    "lookup_file",
    "lookup_token_caption",
    "proposed_fields",
    "read_lookup_query",
    "select_fields",
]
