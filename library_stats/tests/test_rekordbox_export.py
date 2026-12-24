"""Tests for the Rekordbox XML collection export.

Changed in 3.8.0: new module - parses the written XML back and checks track
order, fields, escaping, URL-quoted locations and the playlist tree (WP-10).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

import pytest
from mutagen.flac import FLAC
from pydub import AudioSegment

from library_stats.core.rekordbox_export import export_rekordbox

#: Rekordbox's ``Location`` prefix for a local file URL.
_LOCATION_PREFIX = "file://localhost/"


def _build(path: Path, **tags: str) -> Path:
    """Write a silent FLAC with the given Vorbis-comment tags."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        AudioSegment.silent(duration=2000).export(str(path), format="flac")
    except Exception as exc:  # pragma: no cover - host without encoder
        pytest.skip(f"this host cannot encode FLAC ({type(exc).__name__})")
    audio = FLAC(str(path))
    if audio.tags is None:
        audio.add_tags()
    for key, value in tags.items():
        audio[key] = [value]
    audio.save()
    return path


@pytest.fixture
def library(tmp_path: Path) -> Path:
    """Two albums written out of track order, one with XML-special text."""
    root = tmp_path / "music"
    _build(
        root / "beta" / "03 third.flac",
        artist="Beta Artist",
        album="Beta Album",
        albumartist="Beta Artist",
        title='Third "Song"',
        tracknumber="3",
        genre="Rock & Roll",
        initialkey="Am",
        bpm="128",
    )
    _build(
        root / "beta" / "01 first.flac",
        artist="Beta Artist",
        album="Beta Album",
        albumartist="Beta Artist",
        title="First Song",
        tracknumber="1",
        initialkey="C",
        bpm="120",
    )
    _build(
        root / "alpha" / "02 second.flac",
        artist="Alpha Artist",
        album="Alpha Album",
        albumartist="Alpha Artist",
        title="Second Song",
        tracknumber="2",
        bpm="100",
    )
    return root


def test_export_parses_back_with_same_order_and_fields(
    library: Path, tmp_path: Path
) -> None:
    out = tmp_path / "library.xml"
    count = export_rekordbox(str(library), str(out))

    assert count == 3
    root = ET.parse(out).getroot()
    assert root.tag == "DJ_PLAYLISTS"
    assert root.attrib["Version"] == "1.0.0"
    collection = root.find("COLLECTION")
    assert collection is not None
    assert collection.attrib["Entries"] == "3"
    tracks = collection.findall("TRACK")
    assert [track.attrib["TrackID"] for track in tracks] == ["1", "2", "3"]
    assert [track.attrib["Name"] for track in tracks] == [
        "Second Song",
        "First Song",
        'Third "Song"',
    ]
    first = tracks[0]
    assert first.attrib["Artist"] == "Alpha Artist"
    assert first.attrib["Album"] == "Alpha Album"
    assert first.attrib["AverageBpm"] == "100.00"
    assert first.attrib["Tonality"] == ""  # no key tag
    assert first.attrib["TotalTime"] == "2"
    second = tracks[1]
    assert second.attrib["Artist"] == "Beta Artist"
    assert second.attrib["Tonality"] == "8B"
    assert second.attrib["AverageBpm"] == "120.00"
    third = tracks[2]
    assert third.attrib["Artist"] == "Beta Artist"
    assert third.attrib["Genre"] == "Rock & Roll"
    assert third.attrib["Name"] == 'Third "Song"'
    assert third.attrib["Tonality"] == "8A"
    assert third.attrib["AverageBpm"] == "128.00"


def test_location_is_url_quoted_absolute_forward_slash_path(
    library: Path, tmp_path: Path
) -> None:
    out = tmp_path / "library.xml"
    export_rekordbox(str(library), str(out))

    tracks = ET.parse(out).getroot().findall("COLLECTION/TRACK")
    for track in tracks:
        location = track.attrib["Location"]
        assert location.startswith(_LOCATION_PREFIX)
        assert "\\" not in location
        decoded = url2pathname(urlparse(location).path)
        on_disk = Path(decoded)
        assert on_disk.is_absolute()
        assert on_disk.exists()
    names = {
        Path(url2pathname(urlparse(track.attrib["Location"]).path)).name
        for track in tracks
    }
    assert names == {"01 first.flac", "02 second.flac", "03 third.flac"}


def test_playlists_tree_lists_every_track_in_order(
    library: Path, tmp_path: Path
) -> None:
    out = tmp_path / "library.xml"
    export_rekordbox(str(library), str(out))

    root = ET.parse(out).getroot()
    playlists = root.find("PLAYLISTS")
    assert playlists is not None
    root_node = playlists.find("NODE")
    assert root_node is not None
    assert root_node.attrib["Type"] == "0"
    playlist = root_node.find("NODE")
    assert playlist is not None
    assert playlist.attrib["Type"] == "1"
    assert playlist.attrib["Name"] == "music"
    refs = [node.attrib["TrackID"] for node in playlist.findall("TRACK")]
    assert refs == ["1", "2", "3"]


def test_xml_special_characters_are_escaped_and_parse_back(
    tmp_path: Path,
) -> None:
    root_dir = tmp_path / "special"
    _build(
        root_dir / "one.flac",
        artist="A & B <C>",
        album='Al "bum"',
        albumartist="A",
        title="Rock & Roll <Live>",
        tracknumber="1",
        genre="R&B",
    )
    out = tmp_path / "special.xml"
    export_rekordbox(str(root_dir), str(out))

    raw = out.read_text(encoding="utf-8")
    assert "&amp;" in raw
    assert "&lt;" in raw
    track = ET.parse(out).getroot().find("COLLECTION/TRACK")
    assert track is not None
    assert track.attrib["Artist"] == "A & B <C>"
    assert track.attrib["Album"] == 'Al "bum"'
    assert track.attrib["Name"] == "Rock & Roll <Live>"
    assert track.attrib["Genre"] == "R&B"


def test_location_percent_encodes_spaces_and_unicode(tmp_path: Path) -> None:
    root_dir = tmp_path / "my music"
    _build(root_dir / "café song.flac", title="Cafe", tracknumber="1")
    out = tmp_path / "encoded.xml"
    export_rekordbox(str(root_dir), str(out))

    tracks = ET.parse(out).getroot().findall("COLLECTION/TRACK")
    assert len(tracks) == 1
    location = tracks[0].attrib["Location"]
    assert "my%20music" in location
    assert "caf%C3%A9%20song.flac" in location
    assert location.startswith(_LOCATION_PREFIX)
