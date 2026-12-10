"""Tests for album_art_sync.core.pipeline — resolve_and_apply().



Changed in 1.0.1: added an M1 regression suite asserting an unexpected error

yields a readable failure ArtSyncReport instead of None.

Changed in 1.4.0: patches the single handler load the pipeline now uses

(PLAN D55).

"""

from __future__ import annotations

import unittest.mock as mock
from pathlib import Path
from typing import Any

import pytest

from album_art_sync.core.pipeline import resolve_and_apply


def _identity_patch(
    artist_album: tuple[str, str] = ("Artist", "Album"),
    album_artist: str = "",
    album_mbid: str | None = None,
    load_side_effect: BaseException | None = None,
):
    """Patch the single handler load that reads an album's identity tags."""

    handler = mock.MagicMock()

    handler.read_artist_album.return_value = artist_album

    handler.read_album_artist.return_value = album_artist

    handler.read_custom_field.side_effect = lambda name: (
        album_mbid if name == "MUSICBRAINZ_ALBUMID" else None
    )

    kwargs = (
        {"side_effect": load_side_effect}
        if load_side_effect
        else {"return_value": handler}
    )

    return mock.patch(
        "album_art_sync.core.pipeline.TagHandlerFactory.get_handler", **kwargs
    )


@pytest.fixture
def audio_dir(tmp_path: Path) -> Path:

    d = tmp_path / "music"

    d.mkdir()

    return d


@pytest.fixture
def mp3_file(audio_dir: Path) -> Path:

    f = audio_dir / "track.mp3"

    f.write_bytes(b"fake mp3 content")

    return f


@pytest.fixture
def log_cb() -> mock.Mock:

    return mock.Mock()


def _patch_all_sources(
    fanart_return: tuple[list[dict], str] | None = None,
    deezer_return: tuple[list[dict], str] | None = None,
    itunes_return: tuple[list[dict], str] | None = None,
) -> Any:
    """Patch the three source modules *after* filter_and_rank has run.



    This patches the API module ``query`` functions directly so that

    ``source_resolver.resolve()`` receives mocked results.

    """

    def make_fanart(artist, album, mb_ids, cfg, log, cancel, on_pick, **kw):

        if fanart_return and mb_ids:
            log(f"Fanart: {fanart_return[1]}")

            return on_pick(fanart_return[0], artist, "Fanart.tv")

        return None

    def make_deezer(artist, album, log, cancel, on_pick, **kw):

        if deezer_return:
            log(f"Deezer: {deezer_return[1]}")

            return on_pick(deezer_return[0], artist, "Deezer")

        return None

    def make_itunes(artist, album, log, cancel, on_pick, **kw):

        if itunes_return:
            log(f"iTunes: {itunes_return[1]}")

            return on_pick(itunes_return[0], artist, "iTunes Store")

        return None

    return mock.patch.multiple(
        "album_art_sync.api",
        fanart=mock.DEFAULT,
        deezer=mock.DEFAULT,
        itunes=mock.DEFAULT,
    )


class TestResolveAndApply:
    """End-to-end pipeline tests with mocked API sources."""

    def test_fanart_trusted_path_selected(
        self, mp3_file: Path, log_cb: mock.Mock
    ) -> None:
        """Fanart.tv candidate should be selected when available (trusted path)."""

        from album_art_sync.core.ranker import RankedCandidate

        [
            RankedCandidate(
                0, "https://example.com/art.jpg", "Cover", 800, 800, 640000.0, 1.0
            ),
        ]

        with (
            mock.patch(
                "album_art_sync.api.musicbrainz.query", return_value=["mb-uuid"]
            ),
            mock.patch("album_art_sync.api.caa.query", return_value=None),
            mock.patch("album_art_sync.api.fanart.query") as mock_fanart,
            mock.patch("album_art_sync.api.deezer.query"),
            mock.patch("album_art_sync.api.itunes.query"),
            mock.patch(
                "album_art_sync.core.pipeline._download_image",
                return_value=b"image_data",
            ),
            mock.patch("album_art_sync.core.pipeline.apply_artwork", return_value=True),
            mock.patch("album_art_sync.config.settings.load_config", return_value={}),
            _identity_patch(),
        ):
            mock_fanart.return_value = b"fanart_image"

            report = resolve_and_apply(
                str(mp3_file.parent),
                auto_select=True,
                dry_run=False,
                log_callback=log_cb,
            )

        assert report.success is True

        assert report.source == "Fanart.tv"

        assert report.processed == 1

        assert report.selection_audit is not None

    def test_falls_back_to_deezer_when_fanart_empty(
        self, mp3_file: Path, log_cb: mock.Mock
    ) -> None:

        from album_art_sync.core.ranker import RankedCandidate

        [
            RankedCandidate(
                0, "https://deezer.com/art.jpg", "Album Title", 800, 800, 640000.0, 1.0
            ),
        ]

        with (
            mock.patch(
                "album_art_sync.api.musicbrainz.query", return_value=["mb-uuid"]
            ),
            mock.patch("album_art_sync.api.caa.query", return_value=None),
            mock.patch("album_art_sync.api.fanart.query", return_value=None),
            mock.patch("album_art_sync.api.deezer.query") as mock_deezer,
            mock.patch("album_art_sync.api.itunes.query"),
            mock.patch(
                "album_art_sync.core.pipeline._download_image",
                return_value=b"deezer_data",
            ),
            mock.patch("album_art_sync.core.pipeline.apply_artwork", return_value=True),
            mock.patch("album_art_sync.config.settings.load_config", return_value={}),
            _identity_patch(),
        ):
            mock_deezer.return_value = b"deezer_image"

            report = resolve_and_apply(
                str(mp3_file.parent),
                auto_select=True,
                dry_run=False,
                log_callback=log_cb,
            )

        assert report.success is True

        assert report.source == "Deezer"

    def test_falls_back_to_itunes_when_others_empty(
        self, mp3_file: Path, log_cb: mock.Mock
    ) -> None:

        with (
            mock.patch("album_art_sync.api.musicbrainz.query", return_value=[]),
            mock.patch("album_art_sync.api.fanart.query", return_value=None),
            mock.patch("album_art_sync.api.deezer.query", return_value=None),
            mock.patch("album_art_sync.api.itunes.query", return_value=b"itunes_image"),
            mock.patch(
                "album_art_sync.core.pipeline._download_image",
                return_value=b"itunes_data",
            ),
            mock.patch("album_art_sync.core.pipeline.apply_artwork", return_value=True),
            mock.patch("album_art_sync.config.settings.load_config", return_value={}),
            _identity_patch(),
        ):
            report = resolve_and_apply(
                str(mp3_file.parent),
                auto_select=True,
                dry_run=False,
                log_callback=log_cb,
            )

        assert report.success is True

        assert report.source == "iTunes Store"

    def test_all_sources_empty_returns_no_artwork(
        self, mp3_file: Path, log_cb: mock.Mock
    ) -> None:

        with (
            mock.patch("album_art_sync.api.musicbrainz.query", return_value=[]),
            mock.patch("album_art_sync.api.fanart.query", return_value=None),
            mock.patch("album_art_sync.api.deezer.query", return_value=None),
            mock.patch("album_art_sync.api.itunes.query", return_value=None),
            mock.patch("album_art_sync.config.settings.load_config", return_value={}),
            _identity_patch(),
        ):
            report = resolve_and_apply(
                str(mp3_file.parent),
                auto_select=True,
                dry_run=False,
                log_callback=log_cb,
            )

        assert report.success is False

        assert report.source is None

        assert report.processed == 0

    def test_dry_run_does_not_write(self, mp3_file: Path, log_cb: mock.Mock) -> None:

        with (
            mock.patch(
                "album_art_sync.api.musicbrainz.query", return_value=["mb-uuid"]
            ),
            mock.patch("album_art_sync.api.caa.query", return_value=None),
            mock.patch("album_art_sync.api.fanart.query", return_value=b"fanart_img"),
            mock.patch("album_art_sync.api.deezer.query"),
            mock.patch("album_art_sync.api.itunes.query"),
            mock.patch(
                "album_art_sync.core.pipeline._download_image", return_value=b"data"
            ),
            mock.patch("album_art_sync.config.settings.load_config", return_value={}),
            _identity_patch(),
        ):
            report = resolve_and_apply(
                str(mp3_file.parent),
                auto_select=True,
                dry_run=True,
                log_callback=log_cb,
            )

        assert report.success is True

        assert report.source == "Fanart.tv"

        assert report.processed == 1

    def test_nonexistent_directory_returns_error(
        self, tmp_path: Path, log_cb: mock.Mock
    ) -> None:

        report = resolve_and_apply(
            str(tmp_path / "nonexistent"),
            auto_select=True,
            log_callback=log_cb,
        )

        assert report.success is False

        assert report.errors == 1

    def test_no_audio_files_returns_error(
        self, audio_dir: Path, log_cb: mock.Mock
    ) -> None:

        report = resolve_and_apply(
            str(audio_dir),
            auto_select=True,
            log_callback=log_cb,
        )

        assert report.success is False

        assert report.errors == 1

    def test_metadata_read_failure_returns_error(
        self, mp3_file: Path, log_cb: mock.Mock
    ) -> None:

        with _identity_patch(load_side_effect=ValueError("Corrupt file")):
            report = resolve_and_apply(
                str(mp3_file.parent),
                auto_select=True,
                log_callback=log_cb,
            )

        assert report.success is False

        assert report.errors == 1

    def test_selection_audit_includes_source_chain(
        self, mp3_file: Path, log_cb: mock.Mock
    ) -> None:

        with (
            mock.patch(
                "album_art_sync.api.musicbrainz.query", return_value=["mb-uuid"]
            ),
            mock.patch("album_art_sync.api.caa.query", return_value=None),
            mock.patch("album_art_sync.api.fanart.query", return_value=b"fanart_img"),
            mock.patch("album_art_sync.api.deezer.query"),
            mock.patch("album_art_sync.api.itunes.query"),
            mock.patch(
                "album_art_sync.core.pipeline._download_image", return_value=b"data"
            ),
            mock.patch("album_art_sync.config.settings.load_config", return_value={}),
            _identity_patch(("Beatles", "Abbey Road")),
        ):
            report = resolve_and_apply(
                str(mp3_file.parent),
                auto_select=True,
                dry_run=False,
                log_callback=log_cb,
            )

        assert report.selection_audit is not None

        assert 'Artist: "Beatles"' in report.selection_audit

        assert 'Album: "Abbey Road"' in report.selection_audit

        assert (
            "Cover Art Archive → MusicBrainz → Fanart.tv → Deezer → iTunes"
            in report.selection_audit
        )

        assert "Selected from" in report.selection_audit


class TestResolveAndApplyConfig:
    """Configuration forwarding — min_dimension, match_threshold."""

    def test_min_dimension_passed_to_resolver(
        self, mp3_file: Path, log_cb: mock.Mock
    ) -> None:

        with (
            mock.patch("album_art_sync.api.source_resolver.resolve") as mock_resolve,
            mock.patch("album_art_sync.config.settings.load_config", return_value={}),
            _identity_patch(("A", "B")),
        ):
            mock_resolve.return_value = (None, None)

            resolve_and_apply(
                str(mp3_file.parent),
                auto_select=True,
                min_art_dimension=600,
                album_match_threshold=0.90,
                log_callback=log_cb,
            )

        _kwargs = mock_resolve.call_args[1]

        assert _kwargs["min_art_dimension"] == 600

        assert _kwargs["album_match_threshold"] == 0.90


class TestAlbumMbidForwarding:
    """The MUSICBRAINZ_ALBUMID from the album's files reaches the resolver.



    E2's identifier write is what makes the Cover Art Archive's exact

    release endpoint usable; these tests pin the read -> forward path so a

    missing read cannot silently degrade CAA to the release-group fallback.

    """

    RELEASE_MBID = "db85c244-53e7-441c-bab0-52c9c0d27450"

    def test_release_mbid_read_from_first_file_is_forwarded(
        self, mp3_file: Path, log_cb: mock.Mock
    ) -> None:

        with (
            mock.patch("album_art_sync.api.source_resolver.resolve") as mock_resolve,
            mock.patch("album_art_sync.config.settings.load_config", return_value={}),
            _identity_patch(
                ("Pink Floyd", "The Wall"), album_mbid=self.RELEASE_MBID
            ) as mock_get_handler,
        ):
            mock_resolve.return_value = (None, None)

            report = resolve_and_apply(
                str(mp3_file.parent),
                auto_select=True,
                log_callback=log_cb,
            )

        mock_get_handler.assert_called_once()

        assert mock_get_handler.call_args.args[0].endswith("track.mp3")

        assert mock_resolve.call_args.kwargs["album_mbid"] == self.RELEASE_MBID

        assert report.selection_audit is not None

        assert self.RELEASE_MBID in report.selection_audit

    def test_untagged_album_forwards_an_empty_release_mbid(
        self, mp3_file: Path, log_cb: mock.Mock
    ) -> None:
        """An absent identifier must not become a bogus CAA lookup key."""

        with (
            mock.patch("album_art_sync.api.source_resolver.resolve") as mock_resolve,
            mock.patch("album_art_sync.config.settings.load_config", return_value={}),
            _identity_patch(("A", "B")),
        ):
            mock_resolve.return_value = (None, None)

            report = resolve_and_apply(
                str(mp3_file.parent),
                auto_select=True,
                log_callback=log_cb,
            )

        assert mock_resolve.call_args.kwargs["album_mbid"] == ""

        assert report.selection_audit is not None

        assert "release ID from tags" not in report.selection_audit

    def test_caa_release_hit_short_circuits_every_other_source(
        self, mp3_file: Path, log_cb: mock.Mock
    ) -> None:

        with (
            mock.patch(
                "album_art_sync.api.musicbrainz.query", return_value=["mb-uuid"]
            ) as mock_mb,
            mock.patch(
                "album_art_sync.api.caa.query", return_value=b"caa_image"
            ) as mock_caa,
            mock.patch("album_art_sync.api.fanart.query") as mock_fanart,
            mock.patch("album_art_sync.api.deezer.query") as mock_deezer,
            mock.patch("album_art_sync.api.itunes.query") as mock_itunes,
            mock.patch(
                "album_art_sync.core.pipeline._download_image", return_value=b"data"
            ),
            mock.patch("album_art_sync.core.pipeline.apply_artwork", return_value=True),
            mock.patch("album_art_sync.config.settings.load_config", return_value={}),
            _identity_patch(("Pink Floyd", "The Wall"), album_mbid=self.RELEASE_MBID),
        ):
            report = resolve_and_apply(
                str(mp3_file.parent),
                auto_select=True,
                dry_run=False,
                log_callback=log_cb,
            )

        assert report.success is True

        assert report.source == "Cover Art Archive"

        # CAA was consulted with the exact release id before the MB id lookup.

        assert mock_caa.call_args.kwargs["release_mbid"] == self.RELEASE_MBID

        assert mock_caa.call_args.kwargs["mb_rg_ids"] == []

        mock_mb.assert_not_called()

        mock_fanart.assert_not_called()

        mock_deezer.assert_not_called()

        mock_itunes.assert_not_called()


class TestResolveAndApplyErrorContract:
    """M1 (G4.1): an unexpected error must yield a failure report, never None.



    The function is annotated ``-> ArtSyncReport``; the previous

    ``@handle_audio_errors(reraise=False)`` swallow returned ``None`` and the CLI

    then raised ``AttributeError: 'NoneType' object has no attribute

    'total_files'``.  These tests pin the replacement contract: every field of

    the returned report is readable.

    """

    def test_resolver_exception_returns_readable_failure_report(
        self, mp3_file: Path, log_cb: mock.Mock
    ) -> None:

        with (
            mock.patch(
                "album_art_sync.core.pipeline.source_resolver.resolve",
                side_effect=RuntimeError("resolver exploded"),
            ),
            _identity_patch(),
            mock.patch("album_art_sync.config.settings.load_config", return_value={}),
        ):
            report = resolve_and_apply(
                str(mp3_file.parent),
                auto_select=True,
                dry_run=False,
                log_callback=log_cb,
            )

        assert report is not None

        assert report.success is False

        assert report.errors == 1

        assert report.total_files == 0

        assert report.processed == 0

        assert any("Error:" in entry for entry in report.log_entries)

    def test_apply_exception_returns_readable_failure_report(
        self, mp3_file: Path, log_cb: mock.Mock
    ) -> None:

        with (
            mock.patch(
                "album_art_sync.core.pipeline.source_resolver.resolve",
                return_value=(b"image_bytes", "Fanart.tv"),
            ),
            mock.patch(
                "album_art_sync.core.pipeline.apply_artwork",
                side_effect=RuntimeError("apply exploded"),
            ),
            _identity_patch(),
            mock.patch("album_art_sync.config.settings.load_config", return_value={}),
        ):
            report = resolve_and_apply(
                str(mp3_file.parent),
                auto_select=True,
                dry_run=False,
                log_callback=log_cb,
            )

        assert report.success is False

        assert report.errors == 1

        assert report.total_files == 0

        assert any("Error:" in entry for entry in report.log_entries)


class TestPerFolderGrouping:
    """Changed in 3.3.0: one album per folder, each resolved on its own (Q-2).

    The shape Album Genre Tagger shipped in D-35: a tree run reads each folder's
    identity, looks that album up once, and writes the cover to that folder only.
    A folder that fails is skipped when the run has several; a single-folder run
    keeps the whole-call failure contract the error tests above pin.
    """

    @staticmethod
    def _tree(tmp_path: Path) -> Path:
        root = tmp_path / "library"
        (root / "Album A").mkdir(parents=True)
        (root / "Album B").mkdir()
        (root / "root.mp3").write_bytes(b"root")
        (root / "Album A" / "a1.mp3").write_bytes(b"a1")
        (root / "Album A" / "a2.mp3").write_bytes(b"a2")
        (root / "Album B" / "b1.mp3").write_bytes(b"b1")
        return root

    @staticmethod
    def _handlers(fail_on: str | None = None):
        """A handler per file; its album name is the folder's, so folders differ."""

        def _get(file_path: str):
            folder = Path(file_path).parent.name
            if fail_on is not None and folder == fail_on:
                raise ValueError("corrupt tag")
            name = "Root" if folder == "library" else folder
            handler = mock.MagicMock()
            handler.read_artist_album.return_value = (f"Artist {name}", name)
            handler.read_album_artist.return_value = ""
            handler.read_custom_field.return_value = None
            return handler

        return mock.patch(
            "album_art_sync.core.pipeline.TagHandlerFactory.get_handler",
            side_effect=_get,
        )

    def test_recursive_run_resolves_and_writes_each_folder(
        self, tmp_path: Path, log_cb: mock.Mock
    ) -> None:
        root = self._tree(tmp_path)
        with (
            mock.patch(
                "album_art_sync.core.pipeline.source_resolver.resolve",
                return_value=(b"image", "Fanart.tv"),
            ) as resolve,
            mock.patch(
                "album_art_sync.core.pipeline.apply_artwork", return_value=True
            ) as apply,
            self._handlers(),
            mock.patch("album_art_sync.core.pipeline.load_config", return_value={}),
        ):
            report = resolve_and_apply(
                str(root), dry_run=False, log_callback=log_cb, recursive=True
            )

        assert resolve.call_count == 3
        assert [Path(c.kwargs["path"]).name for c in apply.call_args_list] == [
            "library",
            "Album A",
            "Album B",
        ]
        assert [sorted(c.kwargs["files"]) for c in apply.call_args_list] == [
            ["root.mp3"],
            ["a1.mp3", "a2.mp3"],
            ["b1.mp3"],
        ]
        assert report.success is True
        assert report.total_files == 4
        assert report.processed == 4
        assert report.skipped == 0
        assert report.errors == 0
        assert report.folders == 3
        assert report.source == "Fanart.tv"

    def test_recursive_report_states_scope_and_folder_headers(
        self, tmp_path: Path, log_cb: mock.Mock
    ) -> None:
        root = self._tree(tmp_path)
        with (
            mock.patch(
                "album_art_sync.core.pipeline.source_resolver.resolve",
                return_value=(b"image", "Fanart.tv"),
            ),
            mock.patch("album_art_sync.core.pipeline.apply_artwork", return_value=True),
            self._handlers(),
            mock.patch("album_art_sync.core.pipeline.load_config", return_value={}),
        ):
            report = resolve_and_apply(
                str(root), dry_run=True, log_callback=log_cb, recursive=True
            )

        log_text = "".join(report.log_entries)
        assert "Sub-folders: yes" in log_text
        assert "FOLDER: ." in log_text
        assert "FOLDER: Album A" in log_text
        assert "FOLDER: Album B" in log_text
        assert 'Album: "Artist Album A"  Album: "Album A"' not in log_text

    def test_flat_run_keeps_the_root_alone(
        self, tmp_path: Path, log_cb: mock.Mock
    ) -> None:
        root = self._tree(tmp_path)
        with (
            mock.patch(
                "album_art_sync.core.pipeline.source_resolver.resolve",
                return_value=(b"image", "Fanart.tv"),
            ) as resolve,
            mock.patch("album_art_sync.core.pipeline.apply_artwork", return_value=True),
            self._handlers(),
            mock.patch("album_art_sync.core.pipeline.load_config", return_value={}),
        ):
            report = resolve_and_apply(
                str(root), dry_run=False, log_callback=log_cb, recursive=False
            )

        assert resolve.call_count == 1
        assert report.folders == 1
        assert report.total_files == 1
        assert report.processed == 1
        log_text = "".join(report.log_entries)
        assert "Sub-folders: no" in log_text
        assert "FOLDER:" not in log_text

    def test_dry_run_resolves_each_folder_and_writes_nothing(
        self, tmp_path: Path, log_cb: mock.Mock
    ) -> None:
        root = self._tree(tmp_path)
        with (
            mock.patch(
                "album_art_sync.core.pipeline.source_resolver.resolve",
                return_value=(b"image", "Deezer"),
            ),
            mock.patch("album_art_sync.core.pipeline.apply_artwork") as apply_dry,
            self._handlers(),
            mock.patch("album_art_sync.core.pipeline.load_config", return_value={}),
        ):
            report = resolve_and_apply(
                str(root), dry_run=True, log_callback=log_cb, recursive=True
            )

        apply_dry.assert_not_called()
        assert report.processed == 4

    def test_recursive_identity_failure_skips_only_that_folder(
        self, tmp_path: Path, log_cb: mock.Mock
    ) -> None:
        root = self._tree(tmp_path)
        with (
            mock.patch(
                "album_art_sync.core.pipeline.source_resolver.resolve",
                return_value=(b"image", "Fanart.tv"),
            ),
            mock.patch(
                "album_art_sync.core.pipeline.apply_artwork", return_value=True
            ) as apply,
            self._handlers(fail_on="Album B"),
            mock.patch("album_art_sync.core.pipeline.load_config", return_value={}),
        ):
            report = resolve_and_apply(
                str(root), dry_run=False, log_callback=log_cb, recursive=True
            )

        assert apply.call_count == 2
        assert report.success is True
        assert report.processed == 3
        assert report.skipped == 1
        assert report.errors == 1
        log_text = "".join(report.log_entries)
        assert "[SKIP FOLDER] Album B" in log_text
        assert "Sub-folders: yes" in log_text

    def test_recursive_lookup_failure_skips_only_that_folder(
        self, tmp_path: Path, log_cb: mock.Mock
    ) -> None:
        root = self._tree(tmp_path)

        def _resolve(**kwargs: Any) -> tuple[bytes, str]:
            if kwargs["artist"] == "Artist Album B":
                raise RuntimeError("network went away")
            return b"image", "Fanart.tv"

        with (
            mock.patch(
                "album_art_sync.core.pipeline.source_resolver.resolve",
                side_effect=_resolve,
            ) as resolve,
            mock.patch(
                "album_art_sync.core.pipeline.apply_artwork", return_value=True
            ) as apply,
            self._handlers(),
            mock.patch("album_art_sync.core.pipeline.load_config", return_value={}),
        ):
            report = resolve_and_apply(
                str(root), dry_run=False, log_callback=log_cb, recursive=True
            )

        assert resolve.call_count == 3
        assert apply.call_count == 2
        assert report.processed == 3
        assert report.skipped == 1
        assert report.errors == 1
        assert "[SKIP FOLDER] Album B" in "".join(report.log_entries)

    def test_multiple_sources_are_named_once_each(
        self, tmp_path: Path, log_cb: mock.Mock
    ) -> None:
        root = self._tree(tmp_path)

        def _resolve(**kwargs: Any) -> tuple[bytes, str]:
            source = "Deezer" if kwargs["album"] == "Album B" else "Fanart.tv"
            return b"image", source

        with (
            mock.patch(
                "album_art_sync.core.pipeline.source_resolver.resolve",
                side_effect=_resolve,
            ),
            mock.patch("album_art_sync.core.pipeline.apply_artwork", return_value=True),
            self._handlers(),
            mock.patch("album_art_sync.core.pipeline.load_config", return_value={}),
        ):
            report = resolve_and_apply(
                str(root), dry_run=False, log_callback=log_cb, recursive=True
            )

        assert report.source == "Fanart.tv, Deezer"


class TestStopSignal:
    """Changed in 3.3.1: a stop lands between albums, never inside one."""

    @staticmethod
    def _tree(tmp_path: Path) -> Path:
        return TestPerFolderGrouping._tree(tmp_path)

    @staticmethod
    def _handlers(fail_on: str | None = None):
        return TestPerFolderGrouping._handlers(fail_on)

    def test_a_stop_after_the_first_album_leaves_the_rest_untouched(
        self, tmp_path: Path, log_cb: mock.Mock
    ) -> None:
        root = self._tree(tmp_path)
        # The root runs; the request is seen as Album A starts.
        answers = iter([False, True, True])

        with (
            mock.patch(
                "album_art_sync.core.pipeline.stop_requested",
                side_effect=lambda: next(answers),
            ),
            mock.patch(
                "album_art_sync.core.pipeline.source_resolver.resolve",
                return_value=(b"image", "Fanart.tv"),
            ),
            mock.patch(
                "album_art_sync.core.pipeline.apply_artwork", return_value=True
            ) as apply,
            self._handlers(),
            mock.patch("album_art_sync.core.pipeline.load_config", return_value={}),
        ):
            report = resolve_and_apply(
                str(root), dry_run=False, log_callback=log_cb, recursive=True
            )

        assert apply.call_count == 1
        assert apply.call_args.kwargs["files"] == ["root.mp3"]
        assert report.total_files == 4
        assert report.processed == 1
        assert report.folders == 1
        log_text = "".join(report.log_entries)
        # Three folders in the tree, one done: two never started.
        assert "STOPPED: 2 folder(s) not started." in log_text
        assert "FOLDER: Album A" not in log_text
