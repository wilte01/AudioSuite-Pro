"""metadata_providers.py — Discogs and MusicBrainz text-search providers (WP-8).

The Tag Editor and the Master Driver need release candidates from two public
metadata services without each tool growing its own HTTP client:

* **Discogs** — ``/database/search`` and ``/releases/{id}``.  Discogs needs a
  user token.  The token is resolved through the shared :class:`SecretStore`
  (``DISCOGS_TOKEN`` environment variable, then the encrypted
  ``discogs_token`` value in the suite config via :class:`KeyManager`).  It is
  sent in the ``Authorization`` header, never placed in a URL, and never
  written to a log line, reason or report.
* **MusicBrainz** — WS/2 ``release`` search in JSON.  MusicBrainz asks every
  client to stay at or below one request per second and requires a meaningful
  ``User-Agent``.  This module owns one process-wide :class:`requests.Session`
  and :class:`RateLimiter` for MusicBrainz, and the Audio Fingerprinter's
  MusicBrainz client imports the same two objects, so the suite is one client
  and not two competing ones.

Both providers return normalised :class:`MetadataCandidate` records (provider,
provider ID, score, artist, title, album, year, track count and formats) and a
match confidence built from normalised artist/title/year agreement.  The
normalisation is the same punctuation and curly-quote fold the AcoustID
near-tie break uses (:func:`normalize_match_text`).

Every failure is a named result (``no results``, ``offline``, ``rate limited``,
``bad token``, ``no token`` or ``http error``), never an exception, so a caller
can show what happened and keep working.  No secret appears in ``reason``,
``url`` or the log.

Changed in 3.8.0: new module — the shared lookup layer for WP-8.  The
:class:`RateLimiter` moved here from the Audio Fingerprinter so one limiter
serves both MusicBrainz callers.  The no-token and bad-token reasons point to
the shared Discogs token window instead of only the Tag Editor.
"""

from __future__ import annotations

import logging
import threading
import time
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

import requests

from audio_suite_shared import suite_config
from audio_suite_shared.project_version import declared_version
from audio_suite_shared.secret_store import SecretStore
from audio_suite_shared.security.key_manager import KeyManager

logger = logging.getLogger(f"audio_suite.{__name__}")

#: Discogs API base and the two endpoints this provider uses.
DISCOGS_API_BASE = "https://api.discogs.com"
DISCOGS_SEARCH_URL = f"{DISCOGS_API_BASE}/database/search"
DISCOGS_RELEASES_URL = f"{DISCOGS_API_BASE}/releases"

#: MusicBrainz WS/2 base; the search call appends ``release/``.
MUSICBRAINZ_WS_BASE = "https://musicbrainz.org/ws/2"
MUSICBRAINZ_SEARCH_URL = f"{MUSICBRAINZ_WS_BASE}/release/"

#: MusicBrainz asks every client to stay at or below one request per second.
MUSICBRAINZ_REQUESTS_PER_SECOND = 1.0
#: MusicBrainz requires a meaningful User-Agent identifying the application.
CONTACT_URL = "https://github.com/audio-suite"
USER_AGENT = f"AudioSuite-Pro/{declared_version()} ( {CONTACT_URL} )"

#: One page of candidates per search; neither provider is paginated further.
SEARCH_LIMIT = 10
DEFAULT_TIMEOUT_SECS = 30.0

#: The environment variable and config key for the Discogs token.
DISCOGS_CONFIG_KEY = "discogs_token"
DISCOGS_ENV_VAR = "DISCOGS_TOKEN"
_DISCOGS_STORE = SecretStore(
    config_key=DISCOGS_CONFIG_KEY,
    env_var=DISCOGS_ENV_VAR,
    label="Discogs token",
)

#: The two provider names callers pass and receive.
ProviderName = Literal["discogs", "musicbrainz"]
PROVIDERS: tuple[ProviderName, ...] = ("musicbrainz", "discogs")

#: Named outcomes of one provider search.  ``ok`` carries candidates; the
#: rest explain why the candidate tuple is empty.
SearchStatus = Literal[
    "ok",
    "no results",
    "offline",
    "rate limited",
    "bad token",
    "no token",
    "http error",
]

#: Punctuation folded before comparison, matching the AcoustID tie-break.
RECOVERY_CHARS = str.maketrans({"’": "'", "‘": "'", "`": "'", "´": "'"})


class RateLimiter:
    """Sliding-rate limiter for a single shared client instance.

    Threads acquire ``_lock`` before requesting; each call waits until
    ``min_interval`` seconds have elapsed since the previous request in
    that process, then records its own request time.
    """

    def __init__(self, min_interval: float) -> None:
        self._lock = threading.Lock()
        self._min_interval = max(min_interval, 0.0)
        self._last_request_time = 0.0

    def wait_for_slot(self) -> None:
        """Block until this process is allowed to issue its next request."""
        if self._min_interval <= 0.0:
            return
        with self._lock:
            elapsed = time.monotonic() - self._last_request_time
            if elapsed < self._min_interval:
                time.sleep(self._min_interval - elapsed)
            self._last_request_time = time.monotonic()


#: One process-wide transport for MusicBrainz, shared with the Fingerprinter.
_MUSICBRAINZ_SESSION: requests.Session | None = None
_MUSICBRAINZ_LIMITER = RateLimiter(1.0 / MUSICBRAINZ_REQUESTS_PER_SECOND)
_TRANSPORT_LOCK = threading.Lock()


def musicbrainz_session() -> requests.Session:
    """Return the one process-wide HTTP session for MusicBrainz.

    The session carries the required ``User-Agent``.  The Audio Fingerprinter's
    client uses this function too, so the suite shares one connection pool and
    one identity with the service.
    """
    global _MUSICBRAINZ_SESSION
    with _TRANSPORT_LOCK:
        if _MUSICBRAINZ_SESSION is None:
            session = requests.Session()
            session.headers.update({"User-Agent": USER_AGENT})
            _MUSICBRAINZ_SESSION = session
        return _MUSICBRAINZ_SESSION


def musicbrainz_rate_limiter() -> RateLimiter:
    """Return the one process-wide MusicBrainz rate limiter."""
    return _MUSICBRAINZ_LIMITER


def normalize_match_text(value: str) -> str:
    """Fold text for comparison: case, punctuation, accents and whitespace.

    MusicBrainz and Discogs use typographic apostrophes where a local tag
    usually has an ASCII one, and titles differ by punctuation far more often
    than by wording.  Comparing the folded forms avoids failing a match the
    user would consider exact.  This is the same fold as the AcoustID near-tie
    break, now shared by both metadata providers.
    """
    folded = unicodedata.normalize("NFKD", value.translate(RECOVERY_CHARS))
    stripped = "".join(ch for ch in folded if not unicodedata.combining(ch))
    kept = [ch.lower() for ch in stripped if ch.isalnum() or ch.isspace()]
    return " ".join("".join(kept).split())


@dataclass(frozen=True)
class MetadataCandidate:
    """One normalised release candidate from either provider.

    Attributes:
        provider: ``"discogs"`` or ``"musicbrainz"``.
        provider_id: The provider's own release identifier.
        score: Provider search score, normalised to ``0.0``–``1.0`` when the
            service reports one, else ``0.0``.
        artist: Release artist text.
        title: Release title.
        album: Album title (the same as ``title`` for a release result).
        year: Four-digit release year, or ``""`` when unknown.
        track_count: Number of tracks on the release, or ``None``.
        formats: Media formats the service lists (for example ``("CD",)``).
        confidence: Match confidence from normalised artist/title/year
            agreement, ``0.0``–``1.0``.
        genres: Genres the release is tagged with, when the service supplies
            them.
        labels: Labels the release names, when known.
        track_title: A track-level title when the provider supplied one; a
            release search result leaves this empty.
    """

    provider: str
    provider_id: str
    score: float = 0.0
    artist: str = ""
    title: str = ""
    album: str = ""
    year: str = ""
    track_count: int | None = None
    formats: tuple[str, ...] = ()
    confidence: float = 0.0
    genres: tuple[str, ...] = ()
    labels: tuple[str, ...] = ()
    track_title: str = ""


@dataclass(frozen=True)
class ProviderSearchResult:
    """Outcome of one provider's search.

    Attributes:
        provider: The provider that answered (or was not asked).
        status: A named :data:`SearchStatus`.
        candidates: Normalised candidates, best first; empty unless ``ok``.
        reason: Human-readable explanation for a non-``ok`` outcome.
        url: The request URL (never contains a token).
    """

    provider: str
    status: SearchStatus
    candidates: tuple[MetadataCandidate, ...] = ()
    reason: str = ""
    url: str = ""

    @property
    def ok(self) -> bool:
        """Whether the search returned at least one candidate."""
        return self.status == "ok"


@dataclass(frozen=True)
class ProviderReleaseResult:
    """Outcome of one Discogs release fetch.

    Attributes:
        status: A named :data:`SearchStatus`.
        title: Release title, when found.
        artist: Release artist, when found.
        year: Four-digit year, when known.
        track_count: Number of tracks in the release tracklist.
        formats: Media formats listed on the release.
        genres: Genres and styles combined, in service order.
        labels: Labels named on the release.
        track_titles: Track titles in tracklist order.
        reason: Human-readable explanation for a non-``ok`` outcome.
        url: The request URL (never contains a token).
    """

    status: SearchStatus
    title: str = ""
    artist: str = ""
    year: str = ""
    track_count: int | None = None
    formats: tuple[str, ...] = ()
    genres: tuple[str, ...] = ()
    labels: tuple[str, ...] = ()
    track_titles: tuple[str, ...] = ()
    reason: str = ""
    url: str = ""


def _text(value: object) -> str:
    """Return *value* stripped as text, or ``""`` for empty/None."""
    if value is None:
        return ""
    return str(value).strip()


def _year_text(value: object) -> str:
    """Return a four-digit year from a provider value, or ``""``."""
    if isinstance(value, int):
        return str(value) if 1000 <= value <= 9999 else ""
    text = _text(value)
    if len(text) >= 4 and text[:4].isdigit() and 1000 <= int(text[:4]) <= 9999:
        return text[:4]
    return ""


def _optional_int(value: object) -> int | None:
    """Coerce a provider number to int, or ``None`` when absent/invalid."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    text = _text(value)
    if text.isdigit():
        return int(text)
    return None


def _string_tuple(value: object) -> tuple[str, ...]:
    """Return the non-empty strings in a provider list or scalar."""
    if isinstance(value, str):
        parts: Iterable[object] = [value]
    elif isinstance(value, (list, tuple)):
        parts = value
    else:
        return ()
    found: list[str] = []
    for item in parts:
        text = _text(item)
        if text and text not in found:
            found.append(text)
    return tuple(found)


def _agreement(left: str, right: str) -> float | None:
    """Score two normalised texts: ``None`` when either side is missing."""
    if not left or not right:
        return None
    if left == right:
        return 1.0
    if left in right or right in left:
        return 0.5
    return 0.0


def match_confidence(
    candidate: MetadataCandidate,
    *,
    artist: str = "",
    title: str = "",
    album: str = "",
    year: str = "",
) -> float:
    """Return how well *candidate* agrees with the query tags, ``0.0``–``1.0``.

    Artist and release title each carry 0.4 and the year carries 0.2; a field
    missing from the query is skipped and the remaining weights are
    renormalised, so a file with only artist and album still gets a meaningful
    maximum.  A release candidate's title is the album title, so *album* is
    compared first and *title* is the fallback when the file carries no album
    tag (comparing a track title with a release title would mis-rank the
    correct release).  An exact normalised match scores full credit, and one
    text containing the other scores half.  The year must match exactly.
    """
    components: list[tuple[float, float]] = []
    query_release_title = album or title
    candidate_release_title = candidate.album or candidate.title
    for weight, query_value, candidate_value in (
        (0.4, artist, candidate.artist),
        (0.4, query_release_title, candidate_release_title),
        (0.2, year[:4] if year else "", candidate.year[:4] if candidate.year else ""),
    ):
        query_norm = normalize_match_text(query_value)
        candidate_norm = normalize_match_text(candidate_value)
        score = _agreement(query_norm, candidate_norm)
        if score is not None:
            components.append((weight, score))
    total_weight = sum(weight for weight, _ in components)
    if total_weight <= 0.0:
        return 0.0
    weighted = sum(weight * score for weight, score in components)
    return round(weighted / total_weight, 3)


def _with_confidence(
    result: ProviderSearchResult,
    *,
    artist: str,
    title: str,
    album: str,
    year: str,
) -> ProviderSearchResult:
    """Return *result* with each candidate's confidence filled in and sorted."""
    if not result.candidates:
        return result
    scored = tuple(
        replace(
            candidate,
            confidence=match_confidence(
                candidate, artist=artist, title=title, album=album, year=year
            ),
        )
        for candidate in result.candidates
    )
    ordered = tuple(
        sorted(
            scored,
            key=lambda candidate: (candidate.confidence, candidate.score),
            reverse=True,
        )
    )
    return replace(result, candidates=ordered)


# ── Discogs credential ────────────────────────────────────────────────────────


def _discogs_key_manager() -> KeyManager:
    """Return a KeyManager bound to the shared suite config file."""
    return KeyManager(str(suite_config.CONFIG_PATH))


def load_discogs_token() -> str:
    """Return the Discogs API token, if any is configured.

    Resolution order: ``DISCOGS_TOKEN`` environment variable, then the
    encrypted ``discogs_token`` value in the suite config.  Nothing here logs
    or returns the stored ciphertext.
    """
    return _DISCOGS_STORE.load(_discogs_key_manager(), suite_config.load_value)


def save_discogs_token(token: str) -> None:
    """Encrypt and store the Discogs token; an empty string clears it."""
    _DISCOGS_STORE.save(token, _discogs_key_manager(), suite_config.save_value)


def clear_discogs_token() -> None:
    """Remove the stored Discogs token from the shared config."""
    _DISCOGS_STORE.clear(suite_config.save_value)


def discogs_token_env_active() -> bool:
    """Return True when DISCOGS_TOKEN supplies a token for this run."""
    import os

    return bool(os.environ.get(DISCOGS_ENV_VAR, "").strip())


def has_stored_discogs_token() -> bool:
    """Return True when an encrypted Discogs token is saved in the config."""
    stored = suite_config.load_value(DISCOGS_CONFIG_KEY, "")
    return isinstance(stored, str) and bool(stored.strip())


def describe_discogs_token_state() -> str:
    """Return the current token state for the shared token window."""
    if discogs_token_env_active():
        return f"A token is active from the {DISCOGS_ENV_VAR} environment variable."
    if load_discogs_token():
        return "A token is stored (encrypted) in the suite config."
    return "No Discogs token is stored yet."


def describe_discogs_token() -> str:
    """Return a caption naming where the Discogs token resolves from."""
    if discogs_token_env_active():
        return f"Discogs token: set via the {DISCOGS_ENV_VAR} environment variable."
    if load_discogs_token():
        return "Discogs token: stored (encrypted) in the suite config."
    return (
        "No Discogs token configured — set DISCOGS_TOKEN or click "
        "Discogs token... to store one."
    )


# ── Discogs provider ──────────────────────────────────────────────────────────


class DiscogsClient:
    """Minimal Discogs search and release-fetch client.

    Args:
        token: Discogs API token.  ``None`` resolves through
            :func:`load_discogs_token`; an empty result makes search return a
            named ``no token`` result without an HTTP request.
        session: Optional ``requests.Session`` (tests inject one).
        timeout: HTTP timeout in seconds.
        limit: Candidates per search page (at most one page is requested).
        rate_limiter: Optional limiter; the default is one request per second,
            Discogs' authenticated-call limit.
    """

    def __init__(
        self,
        token: str | None = None,
        *,
        session: requests.Session | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECS,
        limit: int = SEARCH_LIMIT,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        self._token = (load_discogs_token() if token is None else token).strip()
        self._session = session or requests.Session()
        self._session.headers.update({"User-Agent": USER_AGENT})
        self._timeout = timeout
        self._limit = max(1, min(int(limit), 100))
        self._rate_limiter = rate_limiter or RateLimiter(1.0)
        self.last_url = ""

    def _headers(self) -> dict[str, str]:
        """Return request headers; the token stays out of URLs and logs."""
        return {
            "User-Agent": USER_AGENT,
            "Authorization": f"Discogs token={self._token}",
        }

    def _get(
        self, url: str, params: dict[str, str]
    ) -> tuple[requests.Response | None, ProviderSearchResult | None]:
        """Perform one rate-limited GET and map transport errors to a result."""
        if not self._token:
            return None, ProviderSearchResult(
                provider="discogs",
                status="no token",
                reason=(
                    "No Discogs token is configured. Set DISCOGS_TOKEN or click "
                    "Discogs token... to store one."
                ),
                url=url,
            )
        self.last_url = url
        self._rate_limiter.wait_for_slot()
        try:
            response = self._session.get(
                url,
                params=params,
                headers=self._headers(),
                timeout=self._timeout,
            )
        except requests.RequestException as exc:
            logger.warning("Discogs request failed for %s: %s", url, exc)
            return None, ProviderSearchResult(
                provider="discogs",
                status="offline",
                reason=f"Network error querying Discogs: {exc}",
                url=url,
            )
        if response.status_code == 200:
            return response, None
        if response.status_code == 401:
            return None, ProviderSearchResult(
                provider="discogs",
                status="bad token",
                reason=(
                    "Discogs rejected the token (HTTP 401). Check DISCOGS_TOKEN "
                    "or click Discogs token... to store a new one."
                ),
                url=url,
            )
        if response.status_code == 429:
            return None, ProviderSearchResult(
                provider="discogs",
                status="rate limited",
                reason="Discogs rate limit reached (HTTP 429); try again shortly.",
                url=url,
            )
        if response.status_code >= 500:
            return None, ProviderSearchResult(
                provider="discogs",
                status="offline",
                reason=f"Discogs returned HTTP {response.status_code}.",
                url=url,
            )
        return None, ProviderSearchResult(
            provider="discogs",
            status="http error",
            reason=f"Discogs returned HTTP {response.status_code}.",
            url=url,
        )

    @staticmethod
    def _decode_json(
        response: requests.Response, url: str
    ) -> tuple[dict[str, Any] | None, ProviderSearchResult | None]:
        """Decode a JSON body, or return the named parse-failure result."""
        try:
            payload: Any = response.json()
        except ValueError:
            return None, ProviderSearchResult(
                provider="discogs",
                status="offline",
                reason="Discogs returned a non-JSON response.",
                url=url,
            )
        if not isinstance(payload, dict):
            return None, ProviderSearchResult(
                provider="discogs",
                status="offline",
                reason="Discogs returned an unexpected payload shape.",
                url=url,
            )
        return payload, None

    def search(self, query: str) -> ProviderSearchResult:
        """Search Discogs releases for *query*, one page of candidates."""
        url = DISCOGS_SEARCH_URL
        params = {
            "q": query.strip(),
            "type": "release",
            "per_page": str(self._limit),
            "page": "1",
        }
        response, failure = self._get(url, params)
        if failure is not None or response is None:
            return failure or ProviderSearchResult(
                provider="discogs", status="offline", reason="No response.", url=url
            )
        payload, failure = self._decode_json(response, url)
        if failure is not None or payload is None:
            return failure or ProviderSearchResult(
                provider="discogs", status="offline", reason="No payload.", url=url
            )
        raw_results = payload.get("results")
        if not isinstance(raw_results, list):
            return ProviderSearchResult(
                provider="discogs",
                status="offline",
                reason="Discogs returned an unexpected search payload.",
                url=url,
            )
        candidates: list[MetadataCandidate] = []
        for item in raw_results[: self._limit]:
            if not isinstance(item, dict):
                continue
            candidate = _discogs_candidate(item)
            if candidate is not None:
                candidates.append(candidate)
        if not candidates:
            return ProviderSearchResult(
                provider="discogs",
                status="no results",
                reason="Discogs returned no release candidates.",
                url=url,
            )
        return ProviderSearchResult(
            provider="discogs", status="ok", candidates=tuple(candidates), url=url
        )

    def fetch_release(self, release_id: str) -> ProviderReleaseResult:
        """Fetch one Discogs release by its numeric ID."""
        clean_id = release_id.strip()
        url = f"{DISCOGS_RELEASES_URL}/{clean_id}"
        if not clean_id.isdigit():
            return ProviderReleaseResult(
                status="http error",
                reason=f"Invalid Discogs release ID: {release_id!r}",
                url=url,
            )
        response, failure = self._get(url, {})
        if failure is not None or response is None:
            assert failure is not None
            return ProviderReleaseResult(
                status=failure.status, reason=failure.reason, url=url
            )
        payload, failure = self._decode_json(response, url)
        if failure is not None or payload is None:
            assert failure is not None
            return ProviderReleaseResult(
                status=failure.status, reason=failure.reason, url=url
            )
        return _discogs_release(payload, url)


def _split_discogs_title(raw_title: str) -> tuple[str, str]:
    """Split Discogs' ``Artist - Album`` search title into its two parts."""
    if " - " in raw_title:
        artist, album = raw_title.split(" - ", 1)
        return artist.strip(), album.strip()
    return "", raw_title.strip()


def _discogs_candidate(item: dict[str, Any]) -> MetadataCandidate | None:
    """Build one normalised candidate from a Discogs search item."""
    provider_id = _text(item.get("id"))
    raw_title = _text(item.get("title"))
    if not provider_id or not raw_title:
        return None
    artist, album = _split_discogs_title(raw_title)
    raw_score = _optional_int(item.get("score"))
    score = round(raw_score / 100.0, 3) if raw_score is not None else 0.0
    return MetadataCandidate(
        provider="discogs",
        provider_id=provider_id,
        score=max(0.0, min(score, 1.0)),
        artist=artist,
        title=album,
        album=album,
        year=_year_text(item.get("year")),
        track_count=_optional_int(item.get("track_count")),
        formats=_string_tuple(item.get("format")),
        genres=_merge_strings(item.get("genre"), item.get("style")),
        labels=_string_tuple(item.get("label")),
    )


def _merge_strings(*values: object) -> tuple[str, ...]:
    """Combine several provider list values without duplicates."""
    found: list[str] = []
    for value in values:
        for text in _string_tuple(value):
            if text not in found:
                found.append(text)
    return tuple(found)


def _discogs_release(payload: dict[str, Any], url: str) -> ProviderReleaseResult:
    """Parse a Discogs release payload into a typed result."""
    artists = payload.get("artists")
    artist_names: list[str] = []
    artist_aliases: list[str] = []
    if isinstance(artists, list):
        for entry in artists:
            if not isinstance(entry, dict):
                continue
            name = _text(entry.get("anv")) or _text(entry.get("name"))
            if name:
                artist_names.append(name)
            joinphrase = _text(entry.get("join"))
            if joinphrase:
                artist_aliases.append(joinphrase)
    artist = "".join(
        name + (artist_aliases[index] if index < len(artist_aliases) else "")
        for index, name in enumerate(artist_names)
    )
    labels = _string_tuple(
        payload.get("labels")
        and [
            entry.get("name") for entry in payload["labels"] if isinstance(entry, dict)
        ]
    )
    track_titles: list[str] = []
    tracklist = payload.get("tracklist")
    if isinstance(tracklist, list):
        for entry in tracklist:
            if not isinstance(entry, dict):
                continue
            title = _text(entry.get("title"))
            entry_type = _text(entry.get("type_")).lower()
            if title and entry_type in ("", "track"):
                track_titles.append(title)
    formats = _string_tuple(
        payload.get("formats")
        and [
            entry.get("name") for entry in payload["formats"] if isinstance(entry, dict)
        ]
    )
    return ProviderReleaseResult(
        status="ok",
        title=_text(payload.get("title")),
        artist=artist,
        year=_year_text(payload.get("year")),
        track_count=len(track_titles) if track_titles else None,
        formats=formats,
        genres=_merge_strings(payload.get("genres"), payload.get("styles")),
        labels=labels,
        track_titles=tuple(track_titles),
        url=url,
    )


# ── MusicBrainz text search ───────────────────────────────────────────────────


class MusicBrainzSearchClient:
    """MusicBrainz WS/2 text search for releases.

    The client uses the process-wide :func:`musicbrainz_session` and
    :func:`musicbrainz_rate_limiter`, the same pair the Audio Fingerprinter's
    MusicBrainz client uses.  Do not construct a second session or limiter for
    MusicBrainz in another module.

    Args:
        session: Optional session override (tests inject one).
        rate_limiter: Optional limiter override (tests inject one).
        timeout: HTTP timeout in seconds.
        limit: Results per page (at most one page; no offset is requested).
        base_url: WS/2 base URL override for tests.
        user_agent: User-Agent header override.
    """

    def __init__(
        self,
        *,
        session: requests.Session | None = None,
        rate_limiter: RateLimiter | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECS,
        limit: int = SEARCH_LIMIT,
        base_url: str = MUSICBRAINZ_WS_BASE,
        user_agent: str = USER_AGENT,
    ) -> None:
        self._session = session or musicbrainz_session()
        self._session.headers.update({"User-Agent": user_agent})
        self._rate_limiter = rate_limiter or musicbrainz_rate_limiter()
        self._timeout = timeout
        self._limit = max(1, min(int(limit), 100))
        self._search_url = f"{base_url.rstrip('/')}/release/"
        self.last_url = ""

    def search(self, query: str) -> ProviderSearchResult:
        """Search MusicBrainz releases for *query*, one page of candidates."""
        url = self._search_url
        params = {"query": query.strip(), "fmt": "json", "limit": str(self._limit)}
        self.last_url = url
        self._rate_limiter.wait_for_slot()
        try:
            response = self._session.get(url, params=params, timeout=self._timeout)
        except requests.RequestException as exc:
            logger.warning("MusicBrainz search request failed for %s: %s", url, exc)
            return ProviderSearchResult(
                provider="musicbrainz",
                status="offline",
                reason=f"Network error querying MusicBrainz: {exc}",
                url=url,
            )
        if response.status_code == 429:
            return ProviderSearchResult(
                provider="musicbrainz",
                status="rate limited",
                reason="MusicBrainz rate limit reached (HTTP 429); try again shortly.",
                url=url,
            )
        if response.status_code >= 500:
            return ProviderSearchResult(
                provider="musicbrainz",
                status="offline",
                reason=f"MusicBrainz returned HTTP {response.status_code}.",
                url=url,
            )
        if response.status_code != 200:
            return ProviderSearchResult(
                provider="musicbrainz",
                status="http error",
                reason=f"MusicBrainz returned HTTP {response.status_code}.",
                url=url,
            )
        try:
            payload: object = response.json()
        except ValueError:
            return ProviderSearchResult(
                provider="musicbrainz",
                status="offline",
                reason="MusicBrainz returned a non-JSON response.",
                url=url,
            )
        if not isinstance(payload, dict):
            return ProviderSearchResult(
                provider="musicbrainz",
                status="offline",
                reason="MusicBrainz returned an unexpected payload shape.",
                url=url,
            )
        raw_releases = payload.get("releases")
        if not isinstance(raw_releases, list):
            return ProviderSearchResult(
                provider="musicbrainz",
                status="offline",
                reason="MusicBrainz returned an unexpected search payload.",
                url=url,
            )
        candidates: list[MetadataCandidate] = []
        for item in raw_releases[: self._limit]:
            if not isinstance(item, dict):
                continue
            candidate = _musicbrainz_candidate(item)
            if candidate is not None:
                candidates.append(candidate)
        if not candidates:
            return ProviderSearchResult(
                provider="musicbrainz",
                status="no results",
                reason="MusicBrainz returned no release candidates.",
                url=url,
            )
        return ProviderSearchResult(
            provider="musicbrainz", status="ok", candidates=tuple(candidates), url=url
        )


def _musicbrainz_candidate(item: dict[str, Any]) -> MetadataCandidate | None:
    """Build one normalised candidate from a MusicBrainz release search hit."""
    provider_id = _text(item.get("id"))
    title = _text(item.get("title"))
    if not provider_id or not title:
        return None
    artist = _artist_credit(item.get("artist-credit"))
    raw_score = item.get("score")
    score = 0.0
    if isinstance(raw_score, (int, float)) and not isinstance(raw_score, bool):
        score = max(0.0, min(float(raw_score) / 100.0, 1.0))
    year = _year_text(item.get("date")) or _year_text(item.get("first-release-date"))
    formats: list[str] = []
    track_count = _optional_int(item.get("track-count"))
    media = item.get("media")
    if isinstance(media, list):
        counted = 0
        has_count = False
        for medium in media:
            if not isinstance(medium, dict):
                continue
            format_name = _text(medium.get("format"))
            if format_name and format_name not in formats:
                formats.append(format_name)
            count = _optional_int(medium.get("track-count"))
            if count is not None:
                counted += count
                has_count = True
        if track_count is None and has_count:
            track_count = counted
    return MetadataCandidate(
        provider="musicbrainz",
        provider_id=provider_id,
        score=round(score, 3),
        artist=artist,
        title=title,
        album=title,
        year=year,
        track_count=track_count,
        formats=tuple(formats),
    )


def _artist_credit(value: object) -> str:
    """Join a MusicBrainz ``artist-credit`` array honouring join phrases."""
    if not isinstance(value, list):
        return ""
    parts: list[str] = []
    for entry in value:
        if not isinstance(entry, dict):
            continue
        name = _text(entry.get("name"))
        if not name:
            continue
        parts.append(name)
        joinphrase = _text(entry.get("joinphrase"))
        if joinphrase:
            parts.append(joinphrase)
    return "".join(parts)


# ── Combined entry point ──────────────────────────────────────────────────────


def normalise_provider(provider: str) -> ProviderName:
    """Return the canonical provider name, raising ``ValueError`` if unknown."""
    cleaned = provider.strip().lower()
    if cleaned in ("musicbrainz", "discogs"):
        return cleaned  # type: ignore[return-value]
    if cleaned in ("both", "all"):
        raise ValueError("normalise_provider takes one provider, not 'both'")
    raise ValueError(f"Unknown metadata provider: {provider!r}")


def search_providers(
    query: str,
    providers: Sequence[str] = PROVIDERS,
    *,
    artist: str = "",
    title: str = "",
    album: str = "",
    year: str = "",
    token: str | None = None,
    session: requests.Session | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECS,
    limit: int = SEARCH_LIMIT,
    rate_limiter: RateLimiter | None = None,
) -> tuple[ProviderSearchResult, ...]:
    """Search the named providers and return each one's result in order.

    Args:
        query: Free-text search string, e.g. ``"Artist Album"``.
        providers: Provider names (``"musicbrainz"``, ``"discogs"``, or the
            strings ``"both"``/``"all"`` for both).
        artist, title, album, year: Query tags used to compute match
            confidence; release candidates compare their album/title against
            ``album`` when supplied, else ``title``.
        token: Optional Discogs token override (tests); ``None`` resolves the
            configured token.
        session: Optional HTTP session shared by both clients (tests).
        timeout: HTTP timeout in seconds.
        limit: Candidates per provider (one page).
        rate_limiter: Optional limiter for the MusicBrainz client (tests).

    Returns:
        One :class:`ProviderSearchResult` per requested provider.

    Raises:
        ValueError: If a provider name is unknown or the query is blank.
    """
    cleaned_query = query.strip()
    if not cleaned_query:
        raise ValueError("A metadata lookup needs a search query.")
    requested: list[ProviderName] = []
    for raw in providers:
        lowered = raw.strip().lower()
        if lowered in ("both", "all"):
            for provider in PROVIDERS:
                if provider not in requested:
                    requested.append(provider)
            continue
        provider = normalise_provider(lowered)
        if provider not in requested:
            requested.append(provider)
    if not requested:
        raise ValueError("No metadata provider was selected.")
    results: list[ProviderSearchResult] = []
    for provider in requested:
        if provider == "musicbrainz":
            outcome = MusicBrainzSearchClient(
                session=session,
                rate_limiter=rate_limiter,
                timeout=timeout,
                limit=limit,
            ).search(cleaned_query)
        else:
            outcome = DiscogsClient(
                token=token,
                session=session,
                timeout=timeout,
                limit=limit,
                rate_limiter=rate_limiter,
            ).search(cleaned_query)
        results.append(
            _with_confidence(
                outcome, artist=artist, title=title, album=album, year=year
            )
        )
    return tuple(results)


__all__ = [
    "CONTACT_URL",
    "DEFAULT_TIMEOUT_SECS",
    "DISCOGS_API_BASE",
    "DISCOGS_CONFIG_KEY",
    "DISCOGS_ENV_VAR",
    "DISCOGS_RELEASES_URL",
    "DISCOGS_SEARCH_URL",
    "MUSICBRAINZ_SEARCH_URL",
    "MUSICBRAINZ_WS_BASE",
    "PROVIDERS",
    "SEARCH_LIMIT",
    "USER_AGENT",
    "DiscogsClient",
    "MetadataCandidate",
    "MusicBrainzSearchClient",
    "ProviderName",
    "ProviderReleaseResult",
    "ProviderSearchResult",
    "RateLimiter",
    "SearchStatus",
    "clear_discogs_token",
    "describe_discogs_token",
    "describe_discogs_token_state",
    "discogs_token_env_active",
    "has_stored_discogs_token",
    "load_discogs_token",
    "match_confidence",
    "musicbrainz_rate_limiter",
    "musicbrainz_session",
    "normalise_provider",
    "normalize_match_text",
    "save_discogs_token",
    "search_providers",
]
