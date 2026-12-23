"""
core/disc.py  –  CD drive detection, TOC reading via FFmpeg, MusicBrainz lookup.

Changed in 1.0.1: fixed discid import guard to catch OSError/FileNotFoundError
when native libdiscid is missing (discid wheel present but DLL absent).

Dependencies (pip install --break-system-packages):
    musicbrainzngs   – MusicBrainz Web Service client
    discid           – reads disc TOC / calculates MusicBrainz disc ID
                       (optional but best)

If discid is unavailable we fall back to a FFmpeg-based TOC read which gives us
track count and durations but no cryptographic disc ID, so MusicBrainz lookup
uses a text search on the first track rather than an exact disc-id query.

Changed in 1.0.1: the optional-``discid`` import guard now also catches
``OSError`` (incl. ``FileNotFoundError``), because the wheel can import while
the native ``libdiscid`` shared library is absent; the guard previously let
that abort the whole ``cd_ripper`` package import. The guarded name is also
pre-declared ``Any`` via an aliased import, because discid 1.4.2 ships
``py.typed`` and a Module-typed ``discid`` could not be rebound to ``None``
under ``mypy --strict`` once the extra is installed.

Changed in 3.5.1: MusicBrainz disc-ID lookup returns every medium of a
multi-disc release, so ``_apply_release`` now selects the medium that matches
the disc in the drive (disc ID first, then track count and durations) instead
of merging every medium by track position. Each track also carries its
``disc_number`` and ``disc_total`` for the album metadata display.

Changed in 3.8.0: reads CD-TEXT metadata before the MusicBrainz lookup and
adds Discogs candidate search through the shared WP-8 provider; release
application never overrides fields marked as user-edited, and MusicBrainz
network errors degrade to a non-fatal warning so CD-TEXT/manual metadata
still works (WP-9).
"""

import logging as _logging
import os
import string
from typing import Any, Optional

from audio_suite_shared.exceptions import AudioSuiteError
from audio_suite_shared.secure_subprocess import (
    SubprocessSecurityError,
    run_secure_subprocess,
)

# ── optional imports ────────────────────────────────────────────────────────────
# `discid` is pre-declared Any rather than left to the import's Module type so
# the except path can keep it bound to None without an assignment error under
# mypy --strict: discid 1.4.2 ships py.typed, so with the cd-ripping extra
# installed (CI run 38552791651's typecheck leg) `import discid` resolves to a
# typed Module and a bare `discid = None` failed "Incompatible types in
# assignment". The aliased import keeps the public name a plain Any-typed
# module attribute that tests can patch while the real module is still loaded.
discid: Any = None
try:
    import discid as _discid

    discid = _discid
    HAS_DISCID = True
    # discid/musicbrainzngs are declared OPTIONAL extras ([project]
    # optional-dependencies "cd-ripping"), installed when that extra is
    # synced; the import guards then cannot run. Every decision point they
    # down-select (HAS_DISCID / HAS_MBZ) is exercised by tests patching those
    # flags (tests/test_disc_core.py), so only the import-time guards and
    # their env-conditional assignments are excluded (plan D2).
    #
    # discid is a pure-Python wrapper around a C library, so `import discid`
    # can succeed (the wheel is installed) while the native lib is absent —
    # the loader then raises OSError (Linux/Win32) or FileNotFoundError (its
    # OSError subclass). The guard must catch both, or a machine without
    # libdiscid crashes the whole `cd_ripper` package import (CI run
    # 38548380226: exit code 4 on every test leg). On that failure the name
    # stays bound to the None pre-declared above, so the module attribute
    # still resolves for tests patching it.
except (ImportError, OSError):  # pragma: no cover
    HAS_DISCID = False

try:
    import musicbrainzngs as mbz

    mbz.set_useragent("AudioSuiteCDRipper", "1.0", "https://github.com/audio-suite")
    HAS_MBZ = True
except ImportError:  # pragma: no cover
    HAS_MBZ = False


# ── Drive enumeration ────────────────────────────────────────────────────────────


def platform_supported() -> bool:
    """Return whether CD ripping is supported on this OS.

    Extraction (core/ripper.py) is Windows-only (SCSI pass-through via
    ctypes.windll). macOS/Linux support is a possible future enhancement,
    not implemented today.
    """
    return os.name == "nt"


def list_cd_drives() -> list[str]:  # noqa: D401
    """Return a list of drive letters that contain an audio CD (Windows).

    Returns an empty list on non-Windows platforms rather than fabricated
    /dev/cdrom-style paths: extraction can't act on them (see
    core/ripper.py's Windows-only SCSI pass-through), so offering them in
    the UI would just defer the failure to a confusing point later.
    """
    if not platform_supported():
        return []

    drives = []
    import ctypes

    bitmask = ctypes.windll.kernel32.GetLogicalDrives()
    for i, letter in enumerate(string.ascii_uppercase):
        if bitmask & (1 << i):
            drive = f"{letter}:\\"
            dtype = ctypes.windll.kernel32.GetDriveTypeW(drive)
            if dtype == 5:  # DRIVE_CDROM
                drives.append(f"{letter}:")
    return drives


def _ffprobe_tracks(drive: str) -> list[dict[str, Any]]:
    """
    Use ffprobe to read the CD TOC from a drive letter.
    Returns list of {'number': int, 'title': str, 'duration': float}.
    Falls back gracefully if ffprobe isn't on PATH.
    """
    tracks = []
    try:
        result = run_secure_subprocess(
            "ffprobe",
            [
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_entries",
                "stream_tags:format_tags:stream=index,duration",
                f"cdda://{drive}",
            ],
            capture_output=True,
            timeout=30,
        )
        if result.returncode == 0 and result.stdout:
            import json

            data = json.loads(result.stdout)
            streams = data.get("streams", [])
            for s in streams:
                idx = s.get("index", 0)
                dur = float(s.get("duration", 0))
                title = s.get("tags", {}).get("title", f"Track {idx + 1:02d}")
                tracks.append(
                    {
                        "number": idx + 1,
                        "title": title,
                        "duration": dur,
                        "artist": "",
                        "album": "",
                        "year": "",
                        "genre": "",
                    }
                )
    except (SubprocessSecurityError, OSError, ValueError) as _exc:
        _logging.getLogger(__name__).warning(
            "ffprobe TOC read failed: %s", _exc, exc_info=True
        )
    return tracks


# ── Main disc-read function ──────────────────────────────────────────────────────


class DiscInfo:
    """Container returned by read_disc()."""

    def __init__(self) -> None:
        self.drive: str = ""
        self.disc_id: Optional[str] = None
        self.tracks: list[
            dict[str, Any]
        ] = []  # [{number, title, artist, album, year, genre, duration}]
        self.release_info: Optional[dict[str, Any]] = None  # raw MusicBrainz release
        self.mb_releases: list[dict[str, Any]] = []  # multiple candidates if ambiguous
        self.cdtext: Any = None
        self.cdtext_summary: str = "none"
        self.discogs_candidates: list[Any] = []
        self.error: Optional[str] = None


def read_disc(drive: str) -> DiscInfo:
    """
    Read the TOC from *drive* and attempt a MusicBrainz lookup.
    Blocking – call from a worker thread.
    """
    info = DiscInfo()
    info.drive = drive

    # 1. Try libdiscid (most accurate)
    if HAS_DISCID:
        try:
            disc = discid.read(drive)
            info.disc_id = disc.id
            info.tracks = [
                {
                    "number": t.number,
                    "title": f"Track {t.number:02d}",
                    "artist": "",
                    "album": "",
                    "year": "",
                    "genre": "",
                    "duration": t.seconds,
                }
                for t in disc.tracks
            ]
        except (OSError, ValueError, RuntimeError) as e:
            _logging.getLogger(__name__).error(
                "discid read failed: %s", e, exc_info=True
            )
            info.error = f"discid error: {e}"
    else:
        # Fallback: ffprobe
        info.tracks = _ffprobe_tracks(drive)
        if not info.tracks:
            # Last resort: build placeholder tracks (user can edit metadata manually)
            info.tracks = [
                {
                    "number": i + 1,
                    "title": f"Track {i + 1:02d}",
                    "artist": "",
                    "album": "",
                    "year": "",
                    "genre": "",
                    "duration": 0.0,
                }
                for i in range(1)
            ]
            info.error = (
                "Could not read disc TOC automatically. Please check drive and disc."
            )

    # 2. CD-TEXT (local disc metadata) before any network lookup
    _apply_cdtext(info)

    # 3. MusicBrainz lookup
    if HAS_MBZ and not info.error:
        _mb_lookup(info)

    return info


def _apply_cdtext(info: DiscInfo) -> None:
    """Read CD-TEXT from the drive and seed any empty track fields.

    Failures are non-fatal and never set ``info.error``: a disc without
    CD-TEXT simply continues to the network lookup.  Fields that already hold
    a real value are left alone, so CD-TEXT is used before (not instead of)
    the online lookup and never overrides user edits.
    """
    if not platform_supported() or not info.tracks:
        return
    try:
        from cd_ripper.core.drive_handler import read_cdtext

        text = read_cdtext(info.drive.rstrip(":/\\"), lambda _msg: None)
    except (OSError, RuntimeError, ValueError, AudioSuiteError) as exc:
        _logging.getLogger(__name__).debug("CD-TEXT read skipped: %s", exc)
        return
    if text is None or not getattr(text, "has_text", False):
        return
    info.cdtext = text
    info.cdtext_summary = text.summary()
    for track in info.tracks:
        number = int(track.get("number", 0))
        item = text.tracks.get(number)
        title = item.title if item else ""
        artist = item.artist if item else ""
        if title and (
            not track.get("title") or str(track.get("title")).startswith("Track ")
        ):
            track["title"] = title
        if artist and not track.get("artist"):
            track["artist"] = artist
        if text.album_title and not track.get("album"):
            track["album"] = text.album_title
        if text.album_artist and not track.get("album_artist"):
            track["album_artist"] = text.album_artist


def _is_mbz_error(exc: BaseException) -> bool:
    """Return True when *exc* belongs to musicbrainzngs' error hierarchy."""
    error_type = getattr(mbz, "MusicBrainzError", None)
    return (
        isinstance(error_type, type)
        and issubclass(error_type, BaseException)
        and isinstance(exc, error_type)
    )


def _mb_lookup(info: DiscInfo) -> None:
    """Populate info.mb_releases and info.release_info via MusicBrainz."""
    try:
        if info.disc_id:
            result = mbz.get_releases_by_discid(
                info.disc_id, includes=["artists", "recordings", "release-groups"]
            )
            releases = result.get("disc", {}).get("release-list", [])
        else:
            # Fallback: search by track count
            result = mbz.search_releases(tracks=len(info.tracks), limit=5)
            releases = result.get("release-list", [])

        info.mb_releases = releases

        if releases:
            _apply_release(info, releases[0])

    except Exception as e:
        if not (isinstance(e, (OSError, KeyError, ValueError)) or _is_mbz_error(e)):
            raise
        _logging.getLogger(__name__).error(
            "MusicBrainz lookup failed: %s", e, exc_info=True
        )
        # Non-fatal – user can fill in metadata manually
        info.error = f"MusicBrainz lookup failed: {e}"


def apply_release(info: DiscInfo, release: dict[str, Any]) -> None:
    """Public wrapper so the UI can swap to a different release candidate."""
    _apply_release(info, release)


def _medium_disc_ids(medium: dict[str, Any]) -> set[str]:
    """Return the MusicBrainz disc IDs attached to *medium*."""
    disc_list = medium.get("disc-list", [])
    if isinstance(disc_list, dict):
        disc_list = disc_list.get("disc", [])
    ids: set[str] = set()
    for disc in disc_list or []:
        if isinstance(disc, dict):
            disc_id = disc.get("id")
            if disc_id:
                ids.add(str(disc_id))
    return ids


def _medium_track_count(medium: dict[str, Any]) -> int:
    """Return the number of tracks on *medium*."""
    try:
        count = int(medium.get("track-count", 0))
    except (TypeError, ValueError):
        count = 0
    if count:
        return count
    return len(medium.get("track-list", []))


def _duration_distance(info: DiscInfo, medium: dict[str, Any]) -> float:
    """Return how far *medium*'s track lengths are from the drive's TOC.

    A smaller total means the medium matches the disc in the drive more
    closely; ``inf`` means no track pair had both durations to compare.
    """
    by_position: dict[int, float] = {}
    for index, track in enumerate(medium.get("track-list", []), 1):
        try:
            position = int(track.get("position") or index)
        except (TypeError, ValueError):
            position = index
        rec = track.get("recording", {})
        length_ms = rec.get("length") or track.get("length") or 0
        try:
            by_position[position] = int(length_ms) / 1000.0
        except (TypeError, ValueError):
            continue
    total = 0.0
    compared = 0
    for drive_track in info.tracks:
        try:
            number = int(drive_track.get("number", 0))
            drive_seconds = float(drive_track.get("duration") or 0.0)
        except (TypeError, ValueError):
            continue
        medium_seconds = by_position.get(number)
        if medium_seconds and drive_seconds > 0:
            total += abs(medium_seconds - drive_seconds)
            compared += 1
    return total if compared else float("inf")


def _select_medium(
    info: DiscInfo, medium_list: list[dict[str, Any]]
) -> tuple[dict[str, Any] | None, int]:
    """Return the release medium that belongs to the disc in *info*'s drive.

    MusicBrainz disc-ID lookup returns every medium of a multi-disc release,
    so the response alone cannot say which disc is in the drive. A medium
    whose disc list names the drive's disc ID is the exact match; without a
    disc ID the medium whose track count matches the TOC is used, with track
    durations breaking a tie between equal-length media.

    Args:
        info: The disc read from the drive (disc ID and TOC tracks).
        medium_list: The release's ``medium-list`` from MusicBrainz.

    Returns:
        ``(medium, total_discs)``. ``medium`` is ``None`` when a multi-disc
        release has no medium that matches the drive, so no wrong disc's
        track titles are applied.
    """
    total_discs = len(medium_list)
    if not medium_list:
        return None, 0

    if info.disc_id:
        for medium in medium_list:
            if info.disc_id in _medium_disc_ids(medium):
                return medium, total_discs

    track_count = len(info.tracks)
    if track_count:
        matches = [
            medium
            for medium in medium_list
            if _medium_track_count(medium) == track_count
        ]
        if len(matches) == 1:
            return matches[0], total_discs
        if len(matches) > 1:
            best = min(matches, key=lambda m: _duration_distance(info, m))
            if _duration_distance(info, best) != float("inf"):
                return best, total_discs
            return matches[0], total_discs

    if len(medium_list) == 1:
        return medium_list[0], 1
    return None, total_discs


def _apply_release(info: DiscInfo, release: dict[str, Any]) -> None:
    """Copy MusicBrainz release data into info.tracks."""
    info.release_info = release

    album = release.get("title", "")
    year = release.get("date", "")[:4]
    artist_credit = release.get("artist-credit", [])
    album_artist = "".join(
        a.get("artist", {}).get("name", "") if isinstance(a, dict) else a
        for a in artist_credit
    )

    medium_list = release.get("medium-list", []) or []
    selected, total_discs = _select_medium(info, medium_list)
    if total_discs:
        try:
            declared_total = int(release.get("medium-count", 0))
        except (TypeError, ValueError):
            declared_total = 0
        total_discs = max(total_discs, declared_total)
    recording_map: dict[int, dict[str, Any]] = {}
    disc_number = 0
    if selected is not None:
        try:
            disc_number = int(selected.get("position") or 0)
        except (TypeError, ValueError):
            disc_number = 0
        if disc_number <= 0:
            disc_number = medium_list.index(selected) + 1
        for index, track in enumerate(selected.get("track-list", []), 1):
            try:
                pos = int(track.get("position") or index)
            except (TypeError, ValueError):
                pos = index
            rec = track.get("recording", {})
            recording_map[pos] = {
                "title": rec.get("title", track.get("title", f"Track {pos:02d}")),
                "artist": "".join(
                    a.get("artist", {}).get("name", "") if isinstance(a, dict) else a
                    for a in rec.get("artist-credit", artist_credit)
                )
                or album_artist,
                "duration": int(rec.get("length") or 0) / 1000.0,
            }

    for t in info.tracks:
        num = t["number"]
        rec = recording_map.get(num, {})
        edited = t.get("_user_edited_fields", ())

        def _set(field: str, value: Any) -> None:
            if field not in edited and value not in (None, ""):
                t[field] = value

        _set("title", rec.get("title", t["title"]))
        _set("artist", rec.get("artist", album_artist))
        _set("album_artist", album_artist)
        _set("album", album)
        _set("year", year)
        if selected is not None:
            t["disc_number"] = disc_number
            t["disc_total"] = total_discs
        if rec.get("duration"):
            t["duration"] = rec["duration"]


def format_duration(seconds: float) -> str:
    if seconds <= 0:
        return "--:--"
    m, s = divmod(int(seconds), 60)
    return f"{m}:{s:02d}"
