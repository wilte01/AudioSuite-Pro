"""Tests for the shared Discogs and MusicBrainz metadata providers (WP-8).

Changed in 3.8.0: new module — mocked-HTTP tests for both providers, the
single-page limit, the shared rate limiter, failure outcomes, confidence
normalisation and the token store (no secret in logs or reasons).
"""

from __future__ import annotations

import logging
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
import requests

from audio_suite_shared import metadata_providers as providers
from audio_suite_shared.metadata_providers import (
    DiscogsClient,
    MetadataCandidate,
    MusicBrainzSearchClient,
    match_confidence,
    normalize_match_text,
    search_providers,
)


class FakeResponse:
    """A minimal ``requests.Response`` stand-in."""

    def __init__(self, status_code: int = 200, payload: Any = None) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> Any:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def _discogs_payload() -> dict[str, Any]:
    return {
        "pagination": {"page": 1, "pages": 3, "items": 30, "per_page": 10},
        "results": [
            {
                "id": 249504,
                "title": "Artist - Album One",
                "year": "1999",
                "format": ["CD", "Album"],
                "genre": ["Rock"],
                "style": ["Indie Rock"],
                "label": ["Label One"],
                "score": 95,
            },
            {
                "id": 249505,
                "title": "Artist - Album Two",
                "year": 2004,
                "format": ["Vinyl"],
            },
        ],
    }


def _musicbrainz_payload() -> dict[str, Any]:
    return {
        "count": 2,
        "releases": [
            {
                "id": "11111111-1111-1111-1111-111111111111",
                "title": "Album One",
                "date": "1999-05-01",
                "score": 98,
                "track-count": 12,
                "artist-credit": [
                    {"name": "Artist", "joinphrase": ""},
                ],
                "media": [{"format": "CD", "track-count": 12}],
            },
            {
                "id": "22222222-2222-2222-2222-222222222222",
                "title": "Album Two",
                "score": 60,
                "artist-credit": [{"name": "Other", "joinphrase": ""}],
            },
        ],
    }


class TestDiscogsProvider:
    def test_search_returns_normalised_candidates(self) -> None:
        session = MagicMock()
        session.get.return_value = FakeResponse(200, _discogs_payload())
        client = DiscogsClient(
            "TOKEN", session=session, rate_limiter=providers.RateLimiter(0.0)
        )

        result = client.search("Artist Album")

        assert result.status == "ok"
        assert result.ok is True
        assert len(result.candidates) == 2
        first = result.candidates[0]
        assert first.provider == "discogs"
        assert first.provider_id == "249504"
        assert first.artist == "Artist"
        assert first.title == "Album One"
        assert first.album == "Album One"
        assert first.year == "1999"
        assert first.score == pytest.approx(0.95)
        assert first.formats == ("CD", "Album")
        assert first.genres == ("Rock", "Indie Rock")
        assert first.labels == ("Label One",)

    def test_search_requests_only_one_page_and_no_token_in_url(self) -> None:
        session = MagicMock()
        session.get.return_value = FakeResponse(200, _discogs_payload())
        client = DiscogsClient(
            "SECRET-TOKEN", session=session, rate_limiter=providers.RateLimiter(0.0)
        )

        client.search("Artist Album")

        args, kwargs = session.get.call_args
        assert args[0] == providers.DISCOGS_SEARCH_URL
        params = kwargs["params"]
        assert params["page"] == "1"
        assert "page" not in params or params["page"] == "1"
        assert "offset" not in params
        assert "SECRET-TOKEN" not in args[0]
        assert all("SECRET-TOKEN" not in str(value) for value in params.values())
        assert kwargs["headers"]["Authorization"] == "Discogs token=SECRET-TOKEN"

    def test_bad_token_is_a_named_result_without_the_secret(self, caplog) -> None:
        session = MagicMock()
        session.get.return_value = FakeResponse(401, {"message": "Unauthorized"})
        client = DiscogsClient(
            "SECRET-TOKEN", session=session, rate_limiter=providers.RateLimiter(0.0)
        )
        with caplog.at_level(logging.DEBUG):
            result = client.search("Artist Album")

        assert result.status == "bad token"
        assert result.candidates == ()
        assert "SECRET-TOKEN" not in result.reason
        assert "SECRET-TOKEN" not in result.url
        assert "SECRET-TOKEN" not in caplog.text

    def test_missing_token_makes_no_request(self) -> None:
        session = MagicMock()
        client = DiscogsClient(
            "", session=session, rate_limiter=providers.RateLimiter(0.0)
        )

        result = client.search("Artist Album")

        assert result.status == "no token"
        session.get.assert_not_called()

    @pytest.mark.parametrize(
        ("status_code", "expected"),
        [
            (429, "rate limited"),
            (503, "offline"),
            (404, "http error"),
        ],
    )
    def test_http_failures_are_named_results(
        self, status_code: int, expected: str
    ) -> None:
        session = MagicMock()
        session.get.return_value = FakeResponse(status_code, {})
        client = DiscogsClient(
            "TOKEN", session=session, rate_limiter=providers.RateLimiter(0.0)
        )
        result = client.search("query")
        assert result.status == expected
        assert result.reason

    def test_network_failure_is_offline(self) -> None:
        session = MagicMock()
        session.get.side_effect = requests.ConnectionError("no network")
        client = DiscogsClient(
            "TOKEN", session=session, rate_limiter=providers.RateLimiter(0.0)
        )
        result = client.search("query")
        assert result.status == "offline"

    def test_invalid_json_is_offline(self) -> None:
        session = MagicMock()
        session.get.return_value = FakeResponse(200, ValueError("bad json"))
        client = DiscogsClient(
            "TOKEN", session=session, rate_limiter=providers.RateLimiter(0.0)
        )
        assert client.search("query").status == "offline"

    def test_empty_results_are_no_results(self) -> None:
        session = MagicMock()
        session.get.return_value = FakeResponse(
            200, {"pagination": {"page": 1}, "results": []}
        )
        client = DiscogsClient(
            "TOKEN", session=session, rate_limiter=providers.RateLimiter(0.0)
        )
        assert client.search("query").status == "no results"

    def test_rate_limiter_is_asked_before_each_request(self) -> None:
        limiter = MagicMock()
        session = MagicMock()
        session.get.return_value = FakeResponse(200, _discogs_payload())
        client = DiscogsClient("TOKEN", session=session, rate_limiter=limiter)
        client.search("query")
        limiter.wait_for_slot.assert_called_once()

    def test_fetch_release_parses_tracklist_and_genres(self) -> None:
        session = MagicMock()
        session.get.return_value = FakeResponse(
            200,
            {
                "id": 249504,
                "title": "Album One",
                "year": 1999,
                "artists": [
                    {"name": "Artist", "anv": "Artist", "join": ""},
                ],
                "labels": [{"name": "Label One"}],
                "genres": ["Rock"],
                "styles": ["Indie Rock"],
                "formats": [{"name": "CD"}],
                "tracklist": [
                    {"type_": "heading", "title": "Side A"},
                    {"type_": "track", "title": "Track One"},
                    {"type_": "track", "title": "Track Two"},
                ],
            },
        )
        client = DiscogsClient(
            "TOKEN", session=session, rate_limiter=providers.RateLimiter(0.0)
        )

        release = client.fetch_release("249504")

        assert release.status == "ok"
        assert release.title == "Album One"
        assert release.artist == "Artist"
        assert release.year == "1999"
        assert release.track_count == 2
        assert release.track_titles == ("Track One", "Track Two")
        assert release.genres == ("Rock", "Indie Rock")
        assert release.labels == ("Label One",)
        assert release.formats == ("CD",)

    def test_fetch_release_refuses_a_non_numeric_id_before_request(self) -> None:
        session = MagicMock()
        client = DiscogsClient(
            "TOKEN", session=session, rate_limiter=providers.RateLimiter(0.0)
        )
        result = client.fetch_release("../secret")
        assert result.status == "http error"
        session.get.assert_not_called()


class TestMusicBrainzProvider:
    def test_search_returns_normalised_candidates(self) -> None:
        session = MagicMock()
        session.get.return_value = FakeResponse(200, _musicbrainz_payload())
        client = MusicBrainzSearchClient(
            session=session, rate_limiter=providers.RateLimiter(0.0)
        )

        result = client.search("Artist Album")

        assert result.status == "ok"
        first = result.candidates[0]
        assert first.provider == "musicbrainz"
        assert first.provider_id == "11111111-1111-1111-1111-111111111111"
        assert first.artist == "Artist"
        assert first.title == "Album One"
        assert first.album == "Album One"
        assert first.year == "1999"
        assert first.track_count == 12
        assert first.formats == ("CD",)
        assert first.score == pytest.approx(0.98)

    def test_search_asks_for_one_page_in_json(self) -> None:
        session = MagicMock()
        session.get.return_value = FakeResponse(200, _musicbrainz_payload())
        client = MusicBrainzSearchClient(
            session=session,
            rate_limiter=providers.RateLimiter(0.0),
            limit=10,
        )

        client.search("Artist Album")

        args, kwargs = session.get.call_args
        assert args[0] == providers.MUSICBRAINZ_SEARCH_URL
        params = kwargs["params"]
        assert params["fmt"] == "json"
        assert params["limit"] == "10"
        assert "offset" not in params
        assert "page" not in params

    def test_user_agent_is_set_on_the_session(self) -> None:
        session = MagicMock()
        session.headers = {}
        MusicBrainzSearchClient(
            session=session, rate_limiter=providers.RateLimiter(0.0)
        )
        assert "AudioSuite-Pro" in session.headers["User-Agent"]

    @pytest.mark.parametrize(
        ("status_code", "expected"),
        [
            (429, "rate limited"),
            (500, "offline"),
            (400, "http error"),
        ],
    )
    def test_http_failures_are_named_results(
        self, status_code: int, expected: str
    ) -> None:
        session = MagicMock()
        session.get.return_value = FakeResponse(status_code, {})
        client = MusicBrainzSearchClient(
            session=session, rate_limiter=providers.RateLimiter(0.0)
        )
        assert client.search("query").status == expected

    def test_network_failure_is_offline(self) -> None:
        session = MagicMock()
        session.get.side_effect = requests.Timeout("slow")
        client = MusicBrainzSearchClient(
            session=session, rate_limiter=providers.RateLimiter(0.0)
        )
        assert client.search("query").status == "offline"

    def test_empty_results_are_no_results(self) -> None:
        session = MagicMock()
        session.get.return_value = FakeResponse(200, {"count": 0, "releases": []})
        client = MusicBrainzSearchClient(
            session=session, rate_limiter=providers.RateLimiter(0.0)
        )
        assert client.search("query").status == "no results"

    def test_shared_session_and_limiter_are_the_process_wide_ones(self) -> None:
        client = MusicBrainzSearchClient()
        assert client._session is providers.musicbrainz_session()
        assert client._rate_limiter is providers.musicbrainz_rate_limiter()

    def test_rate_limiter_spaces_requests(self) -> None:
        limiter = providers.RateLimiter(1.0)
        with patch("audio_suite_shared.metadata_providers.time.sleep") as sleep:
            sleep.side_effect = lambda _seconds: None
            limiter._last_request_time = 0.0
            limiter.wait_for_slot()
            limiter.wait_for_slot()
        assert sleep.call_count == 1


class TestConfidenceAndNormalisation:
    def test_normalisation_folds_curly_quotes_and_punctuation(self) -> None:
        folded = normalize_match_text("Don’t Stop! (Remastered)")
        assert folded == "dont stop remastered"
        assert normalize_match_text("Don't Stop (Remastered)") == folded

    def test_exact_artist_title_year_scores_one(self) -> None:
        candidate = MetadataCandidate(
            provider="musicbrainz",
            provider_id="x",
            artist="Artist",
            title="Album One",
            album="Album One",
            year="1999",
        )
        score = match_confidence(
            candidate, artist="Artist", title="Album One", year="1999"
        )
        assert score == pytest.approx(1.0)

    def test_missing_query_fields_are_skipped_and_weights_renormalised(self) -> None:
        candidate = MetadataCandidate(
            provider="discogs",
            provider_id="1",
            artist="Artist",
            title="Album One",
            album="Album One",
        )
        assert match_confidence(candidate, artist="Artist") == pytest.approx(1.0)

    def test_mismatched_candidate_scores_low(self) -> None:
        candidate = MetadataCandidate(
            provider="discogs",
            provider_id="1",
            artist="Other",
            title="Different",
            album="Different",
            year="2004",
        )
        score = match_confidence(
            candidate, artist="Artist", title="Album One", year="1999"
        )
        assert score == pytest.approx(0.0)

    def test_album_tag_is_compared_with_release_title_not_track_title(self) -> None:
        candidate = MetadataCandidate(
            provider="musicbrainz",
            provider_id="1",
            artist="Pink Floyd",
            title="The Dark Side of the Moon",
            album="The Dark Side of the Moon",
            year="1973",
        )
        assert match_confidence(
            candidate,
            artist="Pink Floyd",
            title="Money",
            album="The Dark Side of the Moon",
            year="1973",
        ) == pytest.approx(1.0)
        assert match_confidence(
            candidate, artist="Pink Floyd", title="Money", year="1973"
        ) == pytest.approx(0.6)

    def test_curly_quote_agreement_counts_as_exact(self) -> None:
        candidate = MetadataCandidate(
            provider="musicbrainz",
            provider_id="1",
            artist="Artist",
            title="Don’t Stop",
            album="Don’t Stop",
        )
        assert match_confidence(
            candidate, artist="Artist", title="Don't Stop"
        ) == pytest.approx(1.0)


class TestCombinedSearch:
    def test_both_providers_return_in_order_with_confidence(self) -> None:
        session = MagicMock()

        def fake_get(url: str, **kwargs: Any) -> FakeResponse:
            if url == providers.MUSICBRAINZ_SEARCH_URL:
                return FakeResponse(200, _musicbrainz_payload())
            return FakeResponse(200, _discogs_payload())

        session.get.side_effect = fake_get
        session.headers = {}

        results = search_providers(
            "Artist Album One",
            ("both",),
            artist="Artist",
            title="Album One",
            year="1999",
            token="TOKEN",
            session=session,
            rate_limiter=providers.RateLimiter(0.0),
        )

        assert [result.provider for result in results] == [
            "musicbrainz",
            "discogs",
        ]
        assert all(result.status == "ok" for result in results)
        for result in results:
            assert result.candidates[0].confidence > 0.0
            confidences = [c.confidence for c in result.candidates]
            assert confidences == sorted(confidences, reverse=True)

    def test_unknown_provider_and_blank_query_raise(self) -> None:
        with pytest.raises(ValueError, match="Unknown metadata provider"):
            search_providers("x", ("lastfm",))
        with pytest.raises(ValueError, match="search query"):
            search_providers("   ")


class TestTokenStore:
    def test_token_resolves_from_environment_first(self, monkeypatch) -> None:
        monkeypatch.setenv("DISCOGS_TOKEN", "env-token")
        monkeypatch.setattr(
            providers.suite_config, "load_value", lambda *_args: "stored"
        )
        assert providers.load_discogs_token() == "env-token"

    def test_token_saves_encrypted_and_clears(self, monkeypatch) -> None:
        saved: dict[str, Any] = {}
        monkeypatch.delenv("DISCOGS_TOKEN", raising=False)
        monkeypatch.setattr(
            providers.suite_config,
            "load_value",
            lambda key, default: saved.get(key, default),
        )
        monkeypatch.setattr(
            providers.suite_config,
            "save_value",
            lambda key, value: saved.__setitem__(key, value),
        )
        fake_manager = MagicMock()
        fake_manager.encrypt_string.return_value = "ENCRYPTED"
        fake_manager.decrypt_string.return_value = "TOKEN-VALUE"
        monkeypatch.setattr(providers, "_discogs_key_manager", lambda: fake_manager)

        providers.save_discogs_token("TOKEN-VALUE")
        assert saved[providers.DISCOGS_CONFIG_KEY] == "ENCRYPTED"
        assert providers.load_discogs_token() == "TOKEN-VALUE"
        assert "TOKEN-VALUE" not in providers.describe_discogs_token()

        providers.clear_discogs_token()
        assert saved[providers.DISCOGS_CONFIG_KEY] == ""

    def test_token_state_distinguishes_environment_and_saved(self, monkeypatch) -> None:
        monkeypatch.setenv("DISCOGS_TOKEN", "env-token")
        monkeypatch.setattr(providers.suite_config, "load_value", lambda *_a: "")
        assert providers.discogs_token_env_active() is True
        assert providers.has_stored_discogs_token() is False
        state = providers.describe_discogs_token_state()
        assert "DISCOGS_TOKEN" in state
        assert "env-token" not in state

        monkeypatch.delenv("DISCOGS_TOKEN", raising=False)
        monkeypatch.setattr(
            providers.suite_config, "load_value", lambda *_a: "ENCRYPTED"
        )
        monkeypatch.setattr(providers, "load_discogs_token", lambda: "TOKEN-VALUE")
        assert providers.discogs_token_env_active() is False
        assert providers.has_stored_discogs_token() is True
        state = providers.describe_discogs_token_state()
        assert "stored" in state
        assert "TOKEN-VALUE" not in state

        monkeypatch.setattr(providers.suite_config, "load_value", lambda *_a: "")
        monkeypatch.setattr(providers, "load_discogs_token", lambda: "")
        assert providers.has_stored_discogs_token() is False
        assert "No Discogs token" in providers.describe_discogs_token_state()
