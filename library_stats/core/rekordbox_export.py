"""rekordbox_export.py — Rekordbox XML collection export for Library Stats.

Writes the ``DJ_PLAYLISTS`` document Rekordbox 6/7 and Engine DJ's Import
Assistant read: one ``COLLECTION`` entry per audio file, in the same
album-first order as the M3U and HTML exports, and a ``PLAYLISTS`` tree that
lists those tracks in that order.  Every text value is XML-escaped and every
``Location`` is a URL-quoted absolute path with forward slashes.

Changed in 3.8.0: new module - the Rekordbox XML export (WP-10).
"""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote

from library_stats.core.playlist_export import ExportRow, collect_export_rows

#: The Rekordbox XML format version this writer emits.
REKORDBOX_XML_VERSION = "1.0.0"


def _location(path: str) -> str:
    """Return a Rekordbox ``Location`` URI for *path*.

    The URI is ``file://localhost/`` followed by the URL-quoted absolute path
    with forward slashes.  The drive colon is kept unescaped because Rekordbox
    expects ``file://localhost/C:/Music/...`` on Windows.
    """
    absolute = Path(os.path.abspath(path)).as_posix()
    quoted = quote(absolute.lstrip("/"), safe="/:")
    return f"file://localhost/{quoted}"


def _track_element(track_id: int, row: ExportRow) -> ET.Element:
    """Build one ``COLLECTION`` track element from an ExportRow."""
    return ET.Element(
        "TRACK",
        {
            "TrackID": str(track_id),
            "Name": str(row.title or Path(row.path).stem),
            "Artist": str(row.artist or ""),
            "Album": str(row.album or ""),
            "Genre": str(row.genre or ""),
            "TotalTime": (
                str(int(round(row.duration_secs)))
                if row.duration_secs is not None
                else "0"
            ),
            "AverageBpm": f"{row.bpm:.2f}" if row.bpm is not None else "",
            "Tonality": str(row.camelot or row.key or ""),
            "Location": _location(row.path),
        },
    )


def export_rekordbox(scan_path: str, output_path: str) -> int:
    """Write a Rekordbox XML collection for every audio file under *scan_path*.

    Args:
        scan_path: Root directory to walk recursively.
        output_path: Destination ``.xml`` path (UTF-8).

    Returns:
        The number of tracks written.

    Raises:
        FileNotFoundError: If *scan_path* is not a directory.
        OSError: If the XML file cannot be written.
    """
    rows = collect_export_rows(scan_path)
    count = len(rows)
    dj_playlists = ET.Element("DJ_PLAYLISTS", {"Version": REKORDBOX_XML_VERSION})

    collection = ET.SubElement(dj_playlists, "COLLECTION", {"Entries": str(count)})
    for track_id, row in enumerate(rows, start=1):
        collection.append(_track_element(track_id, row))

    playlists = ET.SubElement(dj_playlists, "PLAYLISTS")
    root = ET.SubElement(playlists, "NODE", {"Type": "0", "Name": "ROOT", "Count": "1"})
    playlist = ET.SubElement(
        root,
        "NODE",
        {
            "Name": Path(os.path.normpath(scan_path)).name or "Library",
            "Type": "1",
            "KeyType": "0",
            "Entries": str(count),
        },
    )
    for track_id in range(1, count + 1):
        ET.SubElement(playlist, "TRACK", {"TrackID": str(track_id)})

    tree = ET.ElementTree(dj_playlists)
    ET.indent(tree, space="  ")
    tree.write(output_path, encoding="UTF-8", xml_declaration=True)
    return count
