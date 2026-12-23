"""Tests for tag_editor.core.lookup and the tag-edit --lookup CLI (WP-8).

Changed in 3.8.0: new module — query prefill, candidate proposal, real-file
apply round trip with dry-run and undo, named provider failures and the CLI
listing/apply/JSON modes.
"""

from __future__ import annotations

import hashlib
import json as json_mod
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner
from pydub import AudioSegment

from audio_suite_shared.batch_undo import (
    list_recent_batches,
    revert_batch_by_id,
)
from audio_suite_shared.cli_schema import validate_payload
from audio_suite_shared.metadata_providers import (
    MetadataCandidate,
    ProviderSearchResult,
)
from audio_suite_shared.tag_helper import read_editable_tags, write_editable_tag
from tag_editor.cli import tag_edit_cli
from tag_editor.core import lookup as lookup_module
from tag_editor.core.lookup import (
    FileLookupResult,
    LookupQuery,
    apply_lookup_fields,
    build_lookup_query,
    lookup_file,
    proposed_fields,
    select_fields,
)
from tag_editor.core.processor import EditResult


def _flac(tmp_path: Path) -> Path:
    path = tmp_path / "track.flac"
    AudioSegment.silent(duration=150).export(str(path), format="flac")
    write_editable_tag(str(path), "artist", "Old Artist")
    write_editable_tag(str(path), "title", "Old Title")
    write_editable_tag(str(path), "album", "Old Album")
    write_editable_tag(str(path), "year", "1990")
    return path


def _candidate(**overrides: object) -> MetadataCandidate:
    data: dict[str, object] = {
        "provider": "musicbrainz",
        "provider_id": "mbid-1",
        "score": 0.9,
        "artist": "New Artist",
        "title": "New Album",
        "album": "New Album",
        "year": "1999",
        "track_count": 10,
        "formats": ("CD",),
        "confidence": 0.8,
        "genres": ("Rock", "Indie"),
    }
    data.update(overrides)
    return MetadataCandidate(**data)  # type: ignore[arg-type]


class TestQueryAndProposals:
    def test_query_prefills_from_real_file_tags(self, tmp_path: Path) -> None:
        path = _flac(tmp_path)
        query = build_lookup_query(path)
        assert query == LookupQuery(
            artist="Old Artist", title="Old Title", album="Old Album", year="1990"
        )
        assert query.text == "Old Artist Old Album"

    def test_query_text_falls_back_through_artist_title_and_album(self) -> None:
        assert LookupQuery(artist="A", title="T").text == "A T"
        assert LookupQuery(album="Album").text == "Album"
        assert LookupQuery(artist="A").text == "A"

    def test_proposed_fields_do_not_overwrite_track_title_with_album(self) -> None:
        proposed = proposed_fields(_candidate())
        assert proposed["artist"] == "New Artist"
        assert proposed["album"] == "New Album"
        assert proposed["year"] == "1999"
        assert proposed["genre"] == "Rock | Indie"
        assert "title" not in proposed

    def test_track_title_is_proposed_when_supplied(self) -> None:
        proposed = proposed_fields(_candidate(track_title="Track One"))
        assert proposed["title"] == "Track One"

    def test_select_fields_limits_and_reports_missing(self) -> None:
        candidate = _candidate()
        assert select_fields(candidate, {}, ["artist", "year"]) == {
            "artist": "New Artist",
            "year": "1999",
        }
        with pytest.raises(ValueError, match="does not propose"):
            select_fields(candidate, {}, ["track"])


class TestLookupFile:
    def test_ok_result_merges_and_sorts_candidates(self, tmp_path: Path) -> None:
        path = _flac(tmp_path)
        results = (
            ProviderSearchResult(
                provider="musicbrainz",
                status="ok",
                candidates=(_candidate(confidence=0.5),),
            ),
            ProviderSearchResult(
                provider="discogs",
                status="ok",
                candidates=(
                    _candidate(provider="discogs", provider_id="d-1", confidence=0.95),
                ),
            ),
        )
        with patch.object(lookup_module, "search_providers", return_value=results):
            result = lookup_file(path, providers=("both",))
        assert result.status == "ok"
        assert [c.provider for c in result.candidates] == ["discogs", "musicbrainz"]

    def test_provider_failure_is_named_and_not_raised(self, tmp_path: Path) -> None:
        path = _flac(tmp_path)
        results = (
            ProviderSearchResult(
                provider="discogs",
                status="bad token",
                reason="Discogs rejected the token (HTTP 401).",
            ),
        )
        with patch.object(lookup_module, "search_providers", return_value=results):
            result = lookup_file(path, providers=("discogs",))
        assert result.status == "bad token"
        assert result.fatal is True
        assert "401" in result.reason
        assert result.candidates == ()

    def test_no_results_is_not_fatal(self, tmp_path: Path) -> None:
        path = _flac(tmp_path)
        results = (ProviderSearchResult(provider="musicbrainz", status="no results"),)
        with patch.object(lookup_module, "search_providers", return_value=results):
            result = lookup_file(path, providers=("musicbrainz",))
        assert result.status == "no results"
        assert result.fatal is False

    def test_edited_fields_drive_the_query_and_album_confidence(
        self, tmp_path: Path
    ) -> None:
        path = _flac(tmp_path)
        captured: dict[str, object] = {}

        def fake_search(
            query: str, providers_arg: object, **kwargs: object
        ) -> tuple[ProviderSearchResult, ...]:
            captured["query"] = query
            captured["providers"] = providers_arg
            captured.update(kwargs)
            return (ProviderSearchResult(provider="musicbrainz", status="ok"),)

        with patch.object(lookup_module, "search_providers", side_effect=fake_search):
            result = lookup_file(
                path,
                providers=("musicbrainz",),
                artist="Edited Artist",
                title="Track",
                album="Edited Album",
                year="2001",
            )
        assert captured["query"] == "Edited Artist Edited Album"
        assert captured["artist"] == "Edited Artist"
        assert captured["title"] == "Track"
        assert captured["album"] == "Edited Album"
        assert captured["year"] == "2001"
        assert result.query == LookupQuery(
            "Edited Artist", "Track", "Edited Album", "2001"
        )

    def test_file_without_query_tags_asks_for_explicit_query(
        self, tmp_path: Path
    ) -> None:
        path = tmp_path / "empty.flac"
        AudioSegment.silent(duration=100).export(str(path), format="flac")
        with patch.object(lookup_module, "search_providers") as search:
            result = lookup_file(path, providers=("musicbrainz",))
        assert result.status == "no results"
        assert "query explicitly" in result.reason
        search.assert_not_called()


class TestApplyAndUndo:
    def test_dry_run_leaves_bytes_and_live_apply_round_trips(
        self, tmp_path: Path
    ) -> None:
        path = _flac(tmp_path)
        before_digest = hashlib.sha256(path.read_bytes()).hexdigest()
        chosen = {"artist": "New Artist", "album": "New Album", "year": "1999"}

        dry = apply_lookup_fields([path], chosen, dry_run=True)
        assert all(item.changed and not item.written for item in dry)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == before_digest
        assert read_editable_tags(str(path))["artist"] == "Old Artist"

        live = apply_lookup_fields([path], chosen, dry_run=False)
        assert all(item.written for item in live)
        values = read_editable_tags(str(path))
        assert values["artist"] == "New Artist"
        assert values["album"] == "New Album"
        assert values["year"] == "1999"
        assert values["title"] == "Old Title"

    def test_live_apply_records_one_undo_batch_that_restores_tags(
        self, tmp_path: Path
    ) -> None:
        path = _flac(tmp_path)
        before = {batch.batch_id for batch in list_recent_batches(limit=500)}
        results = apply_lookup_fields(
            [path], {"artist": "New Artist", "album": "New Album"}
        )
        assert all(item.written for item in results)
        assert read_editable_tags(str(path))["artist"] == "New Artist"
        new_batches = [
            batch
            for batch in list_recent_batches(limit=500)
            if batch.batch_id not in before
        ]
        assert len(new_batches) == 1
        reverted = revert_batch_by_id(new_batches[0].batch_id)
        assert reverted.reverted == 1
        restored = read_editable_tags(str(path))
        assert restored["artist"] == "Old Artist"
        assert restored["album"] == "Old Album"


class TestLookupCli:
    def _result(self, path: Path, *, status: str = "ok") -> FileLookupResult:
        current = read_editable_tags(str(path))
        query = LookupQuery("Old Artist", "Old Title", "Old Album", "1990")
        candidates = (_candidate(),) if status == "ok" else ()
        return FileLookupResult(
            path=path,
            current=current,
            query=query,
            query_text=query.text,
            provider_results=(
                ProviderSearchResult(provider="musicbrainz", status="ok"),
            ),
            candidates=candidates,
            status=status,
            reason=""
            if status == "ok"
            else "No provider returned a release candidate.",
        )

    def test_list_mode_prints_current_and_proposed_fields(self, tmp_path: Path) -> None:
        path = _flac(tmp_path)
        with patch("tag_editor.cli.lookup_file", return_value=self._result(path)):
            result = CliRunner().invoke(
                tag_edit_cli, [str(path), "--lookup", "musicbrainz"]
            )
        assert result.exit_code == 0, result.output
        assert "musicbrainz mbid-1" in result.output
        assert "artist: 'Old Artist' -> 'New Artist'" in result.output
        assert "album: 'Old Album' -> 'New Album'" in result.output

    def test_list_mode_json_conforms_to_schema(self, tmp_path: Path) -> None:
        path = _flac(tmp_path)
        with patch("tag_editor.cli.lookup_file", return_value=self._result(path)):
            result = CliRunner().invoke(
                tag_edit_cli, [str(path), "--lookup", "both", "--json"]
            )
        assert result.exit_code == 0, result.output
        payload = json_mod.loads(result.output)
        assert validate_payload("tag-edit", payload) == []
        assert payload["total"] == 1
        assert any("musicbrainz mbid-1" in line for line in payload["log_entries"])

    def test_apply_dry_run_and_live_selected_fields(self, tmp_path: Path) -> None:
        path = _flac(tmp_path)
        lookup_result = self._result(path)
        with patch("tag_editor.cli.lookup_file", return_value=lookup_result):
            dry = CliRunner().invoke(
                tag_edit_cli,
                [
                    str(path),
                    "--lookup",
                    "musicbrainz",
                    "--candidate",
                    "1",
                    "--fields",
                    "artist,album",
                    "--dry",
                    "--json",
                ],
            )
        assert dry.exit_code == 0, dry.output
        assert read_editable_tags(str(path))["artist"] == "Old Artist"
        dry_payload = json_mod.loads(dry.output)
        assert validate_payload("tag-edit", dry_payload) == []
        assert dry_payload["changed"] == 2
        assert dry_payload["written"] == 0

        with patch("tag_editor.cli.lookup_file", return_value=lookup_result):
            live = CliRunner().invoke(
                tag_edit_cli,
                [
                    str(path),
                    "--lookup",
                    "musicbrainz",
                    "--candidate",
                    "1",
                    "--fields",
                    "artist,album",
                    "--live",
                ],
            )
        assert live.exit_code == 0, live.output
        values = read_editable_tags(str(path))
        assert values["artist"] == "New Artist"
        assert values["album"] == "New Album"
        assert values["year"] == "1990"

    def test_fatal_lookup_exits_one(self, tmp_path: Path) -> None:
        path = _flac(tmp_path)
        base = self._result(path, status="bad token")
        result = FileLookupResult(
            path=base.path,
            current=base.current,
            query=base.query,
            query_text=base.query_text,
            provider_results=base.provider_results,
            status="bad token",
            reason="Discogs rejected the token (HTTP 401).",
        )
        with patch("tag_editor.cli.lookup_file", return_value=result):
            outcome = CliRunner().invoke(
                tag_edit_cli, [str(path), "--lookup", "discogs"]
            )
        assert outcome.exit_code == 1
        assert "401" in outcome.output

    def test_bad_candidate_index_and_missing_fields_are_refused(
        self, tmp_path: Path
    ) -> None:
        path = _flac(tmp_path)
        with patch("tag_editor.cli.lookup_file", return_value=self._result(path)):
            bad_index = CliRunner().invoke(
                tag_edit_cli,
                [str(path), "--lookup", "musicbrainz", "--candidate", "9"],
            )
            bad_field = CliRunner().invoke(
                tag_edit_cli,
                [
                    str(path),
                    "--lookup",
                    "musicbrainz",
                    "--candidate",
                    "1",
                    "--fields",
                    "track",
                ],
            )
        assert bad_index.exit_code == 1
        assert "between 1 and 1" in bad_index.output
        assert bad_field.exit_code == 1
        assert "does not propose" in bad_field.output

    def test_lookup_conflicts_are_usage_errors(self, tmp_path: Path) -> None:
        path = _flac(tmp_path)
        result = CliRunner().invoke(
            tag_edit_cli,
            [str(path), "--lookup", "musicbrainz", "--field", "title"],
        )
        assert result.exit_code == 2
        assert "cannot be combined" in result.output
        result = CliRunner().invoke(tag_edit_cli, [str(path), "--candidate", "1"])
        assert result.exit_code == 2
        assert "need --lookup" in result.output

    def test_unknown_provider_and_bad_query_are_refused(self, tmp_path: Path) -> None:
        path = _flac(tmp_path)
        outcome = CliRunner().invoke(tag_edit_cli, [str(path), "--lookup", "lastfm"])
        assert outcome.exit_code == 2

    def test_failed_edit_is_counted_in_json_errors(self, tmp_path: Path) -> None:
        path = _flac(tmp_path)
        failing = EditResult(
            path=path,
            field="artist",
            old_value="Old Artist",
            new_value="New Artist",
            changed=False,
            written=False,
            error="write refused",
        )
        with (
            patch("tag_editor.cli.lookup_file", return_value=self._result(path)),
            patch("tag_editor.cli.apply_lookup_fields", return_value=[failing]),
        ):
            outcome = CliRunner().invoke(
                tag_edit_cli,
                [
                    str(path),
                    "--lookup",
                    "musicbrainz",
                    "--candidate",
                    "1",
                    "--fields",
                    "artist",
                    "--dry",
                    "--json",
                ],
            )
        assert outcome.exit_code == 1
        payload = json_mod.loads(outcome.output)
        assert validate_payload("tag-edit", payload) == []
        assert payload["errors"] == 1
        assert payload["row_errors"] == ["write refused"]

    def test_lookup_provider_failure_is_json_schema_valid(self, tmp_path: Path) -> None:
        path = _flac(tmp_path)
        result = FileLookupResult(
            path=path,
            current={},
            query=LookupQuery(),
            query_text="Artist Album",
            status="rate limited",
            reason="Discogs rate limit reached (HTTP 429); try again shortly.",
        )
        with patch("tag_editor.cli.lookup_file", return_value=result):
            outcome = CliRunner().invoke(
                tag_edit_cli, [str(path), "--lookup", "discogs", "--json"]
            )
        assert outcome.exit_code == 1
        payload = json_mod.loads(outcome.output)
        assert validate_payload("tag-edit", payload) == []
        assert payload["errors"] == 1
        assert "429" in payload["error"]
