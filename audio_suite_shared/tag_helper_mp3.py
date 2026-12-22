"""
tag_helper_mp3.py — MP3 (ID3) tag handler.

The ``MP3Handler`` implementation, relocated verbatim from
``tag_helper_base.py`` by iteration-7 C2 (plan-governed god-file split).
Import the public surface through ``audio_suite_shared.tag_helper_base``:
this module may be the first tag-helper module imported in a fresh
interpreter: the factory imports this module inside its builder, never at
module level (2.4.1 WP-2).

Changed in 1.2.0: adds ``read_isrcs`` (ID3 ``TSRC``) for the Audio
Fingerprinter's ISRC retrieval (PLAN_feature_expansion.md D29).
Changed in 2.2.0: ``disc`` joins ``EDITABLE_FIELDS`` and maps to the ``TPOS``
frame (inherited by the WAV/AIFF and DSF handlers, which subclass this one),
so the Tag Field Updater's filename source can write a parsed ``%disc%``
(functional backlog F-01).

Changed in 2.4.1: drops the import-order warning — the factory imports
this module inside its builder, so it may be the first tag-helper import
in a fresh interpreter (WP-2).

Changed in 2.4.2: declares ``convention = "id3"`` and implements
``read_field_key`` / ``set_field_key``, so the shared field engine drives ID3
frames instead of each tool walking mutagen itself (WP-6).  The WAV/AIFF and DSF
handlers inherit both through this class.

Changed in 3.7.0: adds custom-field writes and discovery, artwork removal,
lyrics removal, and ID3v2.4 multi-value text writes for the extended Tag
Editor field list (plan WP-7).
"""

import logging
from collections.abc import Callable, Sequence
from typing import Any

from .exceptions import AudioTagError
from .tag_helper_base import _MULTI_VALUE_FIELDS as MULTI_VALUE_FIELDS
from .tag_helper_base import BaseTagHandler, LyricsTags

# Emit through the tag-helper subsystem logger: the logger name is part of
# the module's observable behaviour (pinned by the test suite's caplog
# filters) and must survive the per-format module split unchanged. The name
# tracks tag_helper_base's own namespaced logger (iteration-8 C8), so all
# four format modules keep sharing one logger and their records still reach
# the RotatingFileHandler attached to the "audio_suite" logger.
logger = logging.getLogger("audio_suite.audio_suite_shared.tag_helper_base")


class MP3Handler(BaseTagHandler):
    """Handler for MP3 files using ID3 tags."""

    convention = "id3"
    supports_plain_lyrics = True
    supports_synced_lyrics = True
    supports_multi_value = True
    supports_custom_fields = True

    def load(self) -> None:
        """Load the MP3 file and its ID3 tags.

        Falls back to a tagless MP3 object if the ID3 header is unreadable.
        """
        from mutagen.id3 import ID3
        from mutagen.mp3 import MP3

        try:
            self._audio = MP3(self.path, ID3=ID3)
            self._tags = self._audio.tags
        # Changed in 2.4.1: BLE001 triage (WP-7 of
        # PLAN_2026-11-03_2.4.1_stop_the_drift.md, D-31).
        # BLE001 boundary: a malformed ID3 falls back to tagless
        except Exception as _id3_exc:  # noqa: BLE001
            # ID3 header unreadable — fall back to tagless MP3 load
            logger.debug(
                "ID3 load failed for %s, falling back: %s", self.path, _id3_exc
            )
            self._audio = MP3(self.path)
            self._tags = self._audio.tags

    def save(self) -> None:
        """Save ID3 tags back to the MP3 file."""
        if self._audio is not None:
            self._audio.save()

    def _ensure_tags(self) -> None:
        """Guarantee an ID3 tag container exists, creating one if necessary."""
        if self._tags is None:
            self._audio.add_tags()
            self._tags = self._audio.tags

    def read_field_key(self, key: str) -> str | None:
        """Read one ID3 key: a ``TXXX:desc`` frame or a plain frame id.

        Args:
            key: ``TXXX:DESC`` for a user-text frame, otherwise a four-character
                frame id (``TIT1``, ``TCON`` …).

        Returns:
            The frame's first text value, or None when the frame is absent.
        """
        if key.startswith("TXXX:"):
            return self.read_custom_field(key[5:])
        return self._read_id3_frame_text(key)

    def set_field_key(self, key: str, value: str | None) -> None:
        """Store or remove one ID3 frame, without saving.

        The encoding follows the container's own ID3 version — Latin-1 for a
        v2.3 file, UTF-8 for v2.4 — which is what the per-format tag rules did
        before they were consolidated, so a migrated run does not silently
        re-encode a v2.3 library.

        Args:
            key: ``TXXX:DESC`` or a four-character frame id.
            value: Text to store, or None to remove the frame.

        Raises:
            AudioTagError: If the frame id is not one mutagen knows.
        """
        from mutagen.id3 import TXXX, Frames

        self._ensure_tags()
        if self._tags is None:  # pragma: no cover - _ensure_tags creates one
            raise AudioTagError(f"Could not create an ID3 container in {self.path}")

        if key.startswith("TXXX:"):
            self._tags.delall(key)
            if value is not None:
                self._tags.add(TXXX(encoding=3, desc=key[5:], text=[value]))
            return

        frame_cls = Frames.get(key)
        if frame_cls is None:
            raise AudioTagError(f"Unsupported ID3 frame: {key}")

        version = getattr(self._tags, "version", (2, 3)) or (2, 3)
        encoding = 3 if version >= (2, 4) else 1
        self._tags.delall(key)
        if value is not None:
            self._tags.add(frame_cls(encoding=encoding, text=[value]))

    def read_bpm(self) -> int | None:
        """Read the BPM from the TBPM ID3 frame.

        Returns:
            Integer BPM, or None if the frame is absent or unparseable.
        """
        if self._tags and "TBPM" in self._tags:
            try:
                return int(float(str(self._tags["TBPM"].text[0])))
            except (ValueError, IndexError):
                pass
        return None

    def write_bpm(self, bpm: int) -> None:
        """Write BPM to the TBPM ID3 frame and save.

        Args:
            bpm: Beats-per-minute value to store.
        """
        from mutagen.id3 import TBPM

        self._ensure_tags()
        self._tags.add(TBPM(encoding=3, text=str(bpm)))
        self.save()

    def read_key(self) -> str | None:
        """Read the musical key from the TKEY ID3 frame.

        Returns:
            Key string, or None if absent.
        """
        if self._tags and "TKEY" in self._tags:
            try:
                return str(self._tags["TKEY"].text[0])
            except (ValueError, IndexError):
                pass
        return None

    def write_key(self, key: str) -> None:
        """Write the musical key to the TKEY ID3 frame and save.

        Args:
            key: Key string to store.
        """
        from mutagen.id3 import TKEY

        self._ensure_tags()
        self._tags.add(TKEY(encoding=3, text=key))
        self.save()

    def read_tempo_marking(self) -> str | None:
        """Read the tempo marking from the TXXX:TEMPO custom ID3 frame.

        Returns:
            Tempo marking string, or None if absent.
        """
        from mutagen.id3 import TXXX

        if self._tags:
            for tag in self._tags.values():
                if isinstance(tag, TXXX) and tag.desc == "TEMPO":  # type: ignore[attr-defined]
                    return str(tag.text[0]) if tag.text else None  # type: ignore[attr-defined]
        return None

    def write_tempo_marking(self, marking: str) -> None:
        """Write the tempo marking to the TXXX:TEMPO frame and save.

        Args:
            marking: Tempo label string to store.
        """
        from mutagen.id3 import TXXX

        self._ensure_tags()
        self._tags.add(TXXX(encoding=3, desc="TEMPO", text=marking))
        self.save()

    def read_genre(self) -> str | None:
        """Read genre from the TCON ID3 frame.

        Returns:
            Genre string, or None if absent.
        """
        if self._tags and "TCON" in self._tags:
            try:
                return str(self._tags["TCON"].text[0])
            except (ValueError, IndexError):
                pass
        return None

    def read_mood(self) -> str | None:
        """Read mood from the TMOO ID3 frame.

        Returns:
            Mood string, or None if absent.
        """
        if self._tags and "TMOO" in self._tags:
            try:
                return str(self._tags["TMOO"].text[0])
            except (ValueError, IndexError):
                pass
        return None

    def read_energy(self) -> str | None:
        """Read energy level from the TXXX:ENERGYLEVEL or TXXX:ENERGY frame.

        Returns:
            Energy level string (e.g. ``'5'``), or None if absent.
        """
        if self._tags:
            for frame_id in ("TXXX:ENERGYLEVEL", "TXXX:ENERGY"):
                if frame_id in self._tags:
                    try:
                        return str(self._tags[frame_id].text[0])
                    except (ValueError, IndexError):
                        pass
        return None

    def write_mood(self, mood: str) -> None:
        """Write mood to the TMOO ID3 frame and save.

        Args:
            mood: Mood string to store (e.g. ``'Energetic;Bright;Confident'``).
        """
        from mutagen.id3 import TMOO

        self._ensure_tags()
        self._tags.add(TMOO(encoding=3, text=[mood]))
        self.save()

    def write_mood_confidence(self, confidence: str) -> None:
        """Write mood confidence to the TXXX:MOOD_CONFIDENCE frame and save.

        Args:
            confidence: Confidence value string (e.g. ``'0.87'``).
        """
        from mutagen.id3 import TXXX

        self._ensure_tags()
        self._tags.delall("TXXX:MOOD_CONFIDENCE")
        self._tags.add(TXXX(encoding=3, desc="MOOD_CONFIDENCE", text=[confidence]))
        self.save()

    def write_energy(self, energy: str) -> None:
        """Write energy level to the TXXX:ENERGYLEVEL frame and save.

        Args:
            energy: Energy band string (e.g. ``'5'``).
        """
        from mutagen.id3 import TXXX

        self._ensure_tags()
        self._tags.delall("TXXX:ENERGYLEVEL")
        self._tags.add(TXXX(encoding=3, desc="ENERGYLEVEL", text=[str(energy)]))
        self.save()

    def write_genre(self, genre: str) -> None:
        """Write genre to the TCON ID3 frame and save.

        Args:
            genre: Genre string to store.
        """
        from mutagen.id3 import TCON

        self._ensure_tags()
        self._tags.add(TCON(encoding=3, text=[genre]))
        self.save()

    def embed_artwork(self, jpeg_bytes: bytes) -> None:
        """Embed JPEG cover art in the APIC frame, replacing any existing art.

        Args:
            jpeg_bytes: Raw JPEG image bytes.
        """
        from mutagen.id3 import APIC

        self._ensure_tags()
        self._tags.delall("APIC")
        self._tags.add(
            APIC(
                encoding=3,
                mime="image/jpeg",
                type=3,
                desc="Cover",
                data=jpeg_bytes,
            )
        )
        self.save()

    def extract_artwork(self) -> bytes | None:
        """Extract raw picture bytes from the first APIC (cover art) frame.

        Returns:
            Raw image bytes from the first APIC frame, or None if the file
            carries no cover art.
        """
        if not self._tags:
            return None
        frames = self._tags.getall("APIC")
        if not frames:
            return None
        data: bytes = frames[0].data
        return data

    def remove_artwork(self) -> None:
        """Remove every APIC frame and save when tags are present."""
        if not self._tags:
            return
        self._tags.delall("APIC")
        self.save()

    def read_custom_genre_fields(self) -> dict[str, str | None]:
        """Read suite-specific custom genre fields from TXXX frames.

        Returns:
            Dict mapping field names to values or None.
        """
        fields = (
            "TITLEGENRE",
            "ARTISTGENRE",
            "ALBUMGENRE",
            "ALBUMARTISTGENRE",
            "GENREDERIVED",
        )
        result: dict[str, str | None] = {k: None for k in fields}
        if self._tags:
            for frame in self._tags.getall("TXXX"):
                key = frame.desc.upper()
                if key in result:
                    result[key] = frame.text[0] if frame.text else None
        return result

    def write_genre_sync_result(self, genre: str, derived_value: str) -> None:
        """Write the resolved genre (TCON) and GENREDERIVED marker (TXXX) and save.

        Args:
            genre:         Genre string for the standard TCON frame.
            derived_value: Value for the TXXX:GENREDERIVED custom frame.
        """
        from mutagen.id3 import TCON, TXXX

        self._ensure_tags()
        self._tags.add(TCON(encoding=3, text=[genre]))
        self._tags.delall("TXXX:GENREDERIVED")
        self._tags.add(TXXX(encoding=3, desc="GENREDERIVED", text=[derived_value]))
        self.save()

    def write_album_genre_result(
        self, album_genre: str, derived_marker: str = "Y"
    ) -> None:
        """Write the consolidated ALBUMGENRE tag and ALBUMDERIVED marker, then save.

        Used by Album Genre Tagger to persist the album-level consolidated
        genre string and flag the file as having been processed.

        Args:
            album_genre: Consolidated, semicolon-separated genre string to
                store in the TXXX:ALBUMGENRE custom frame.
            derived_marker: Value for the TXXX:ALBUMDERIVED custom frame.
                Defaults to "Y".
        """
        from mutagen.id3 import TXXX

        self._ensure_tags()
        self._tags.delall("TXXX:ALBUMGENRE")
        self._tags.add(TXXX(encoding=3, desc="ALBUMGENRE", text=[album_genre]))
        self._tags.delall("TXXX:ALBUMDERIVED")
        self._tags.add(TXXX(encoding=3, desc="ALBUMDERIVED", text=[derived_marker]))
        self.save()

    def read_artist_album(self) -> tuple[str, str]:
        """Read TPE1 (artist) and TALB (album) ID3 frames.

        Returns:
            Two-tuple ``(artist, album)``, defaulting to ``'Unknown'``.
        """
        artist = "Unknown"
        album = "Unknown"
        if self._tags:
            try:
                if self._tags.get("TPE1"):
                    artist = str(self._tags["TPE1"].text[0])
                if self._tags.get("TALB"):
                    album = str(self._tags["TALB"].text[0])
            except (ValueError, IndexError):
                pass
        return artist, album

    def read_artist_title(self) -> tuple[str, str]:
        """Read TPE1 (artist) and TIT2 (title) ID3 frames.

        Returns:
            Two-tuple ``(artist, title)``, defaulting to ``'Unknown'``.
        """
        artist = "Unknown"
        title = "Unknown"
        if self._tags:
            try:
                if self._tags.get("TPE1"):
                    artist = str(self._tags["TPE1"].text[0])
                if self._tags.get("TIT2"):
                    title = str(self._tags["TIT2"].text[0])
            except (ValueError, IndexError):
                pass
        return artist, title

    def read_album_artist(self) -> str | None:
        """Read the Album Artist from the TPE2 ID3 frame.

        Returns:
            Album artist string, or None if absent.
        """
        if self._tags and "TPE2" in self._tags:
            try:
                return str(self._tags["TPE2"].text[0])
            except (ValueError, IndexError):
                return None
        return None

    def has_artwork(self) -> bool:
        """Return True if at least one APIC (cover art) frame is present.

        Returns:
            True when an APIC frame exists in the ID3 tag container.
        """
        return bool(self._tags) and bool(self._tags.getall("APIC"))

    def read_replaygain(self) -> tuple[str | None, str | None]:
        """Read ReplayGain gains from ``TXXX:REPLAYGAIN_*`` frames.

        Description matching is case-insensitive.

        Returns:
            Two-tuple ``(track_gain, album_gain)``, or None for each absent
            or empty frame.
        """
        track_gain: str | None = None
        album_gain: str | None = None
        if self._tags:
            for frame in self._tags.getall("TXXX"):
                desc = str(frame.desc).upper()
                if desc == "REPLAYGAIN_TRACK_GAIN" and frame.text:
                    track_gain = str(frame.text[0])
                elif desc == "REPLAYGAIN_ALBUM_GAIN" and frame.text:
                    album_gain = str(frame.text[0])
        return track_gain, album_gain

    def read_custom_field(self, name: str) -> str | None:
        """Read one custom tag from the ``TXXX`` frame with a matching description.

        Description matching is case-insensitive.

        Args:
            name: Canonical field name, e.g. ``'MUSICBRAINZ_ALBUMID'``.

        Returns:
            The frame's first value as a string, or None if absent or empty.
        """
        if not self._tags:
            return None
        target = name.upper()
        for frame in self._tags.getall("TXXX"):
            if str(frame.desc).upper() == target and frame.text:
                return str(frame.text[0])
        return None

    def read_custom_fields(self) -> dict[str, str]:
        """Return every ``TXXX`` description and its first value.

        ``SYNCEDLYRICS`` is a lyric slot rather than a user custom field, so
        it is left out to avoid a duplicate column in the extended editor.

        Returns:
            Description -> first value, in stored order.
        """
        found: dict[str, str] = {}
        seen: set[str] = set()
        if not self._tags:
            return found
        for frame in self._tags.getall("TXXX"):
            name = str(frame.desc)
            lower = name.lower()
            if not name or lower in seen or lower == "syncedlyrics":
                continue
            if not frame.text:
                continue
            seen.add(lower)
            found[name] = str(frame.text[0])
        return found

    def write_custom_field(self, name: str, value: str | None) -> None:
        """Write or remove one ``TXXX`` custom frame and save.

        Description matching is case-insensitive, so a rewrite replaces the
        existing spelling instead of leaving a duplicate frame behind.

        Args:
            name: TXXX description, e.g. ``'MUSICBRAINZ_ALBUMID'``.
            value: Value to store, or ``None`` to remove the frame.
        """
        from mutagen.id3 import TXXX

        cleaned = name.strip()
        if not cleaned:
            raise AudioTagError("A custom field needs a name")
        self._ensure_tags()
        target = cleaned.upper()
        for frame in list(self._tags.getall("TXXX")):
            if str(frame.desc).upper() == target:
                self._tags.delall(f"TXXX:{frame.desc}")
        if value is not None:
            self._tags.add(TXXX(encoding=3, desc=cleaned, text=[value]))
        self.save()

    def read_isrcs(self) -> tuple[str, ...]:
        """Read the ISRCs stored in the ``TSRC`` ID3 frame(s).

        ``TSRC`` is a multi-value text frame, so every value of every frame is
        returned rather than only the first — a recording can be registered
        under more than one ISRC, and truncating it would under-report them.
        Inherited unchanged by the WAV/AIFF and DSF handlers, which are
        ID3-backed too.

        Returns:
            Every non-empty ISRC, deduplicated, in frame order.
        """
        if not self._tags:
            return ()
        found: list[str] = []
        for frame in self._tags.getall("TSRC"):
            values = getattr(frame, "text", None) or []
            for value in values:
                text = str(value).strip()
                if text and text not in found:
                    found.append(text)
        return tuple(found)

    def read_disc_number(self) -> str | None:
        """Read the disc number from the TPOS ID3 frame.

        Returns:
            The disc number string, or None if absent or unreadable.
        """
        if self._tags and "TPOS" in self._tags:
            try:
                return str(self._tags["TPOS"].text[0])
            except (ValueError, IndexError):
                return None
        return None

    def write_synced_lyrics(self, lrc_text: str | None) -> None:
        """Embed LRC lyrics as an ID3 SYLT frame and save.

        Uses ``SYLT`` with ``format=2`` (enhanced text / LRC), ``type=1``
        (lyrics) and the neutral ``lang="XXX"`` description key so players
        recognise the frame as synchronised lyrics. Any existing SYLT frame
        is replaced. ``None`` removes the synced lyric frames instead.

        Any legacy ``TXXX:SYNCEDLYRICS`` frames (written by MusicBrainz
        Picard and similar taggers) are also removed to prevent duplicates.

        Args:
            lrc_text: LRC lyrics text, or ``None`` to remove synced lyrics.

        Raises:
            LrcParseError: If *lrc_text* contains lyric text without a
                timestamp or a malformed ``[offset:]`` tag.
        """
        from mutagen.id3 import SYLT

        if lrc_text is None:
            if not self._tags:
                return
            self._tags.delall("SYLT")
            self._tags.delall("TXXX:SYNCEDLYRICS")
            self.save()
            return

        from .lrc_handler import parse_lrc

        document = parse_lrc(lrc_text)
        self._ensure_tags()
        self._tags.delall("SYLT")
        self._tags.delall("TXXX:SYNCEDLYRICS")
        self._tags.add(
            SYLT(
                encoding=3,
                lang="XXX",
                format=2,
                type=1,
                desc="",
                text=[(line.text, line.timestamp_ms) for line in document.lines],
            )
        )
        self.save()

    def read_synced_lyrics(self) -> str | None:
        """Return LRC-formatted lyrics from the first SYLT lyric frame.

        Only SYLT frames flagged as lyrics (``type == 1``) are considered;
        the first matching frame is used.

        Falls back to the ``TXXX:SYNCEDLYRICS`` custom frame (the
        convention used by MusicBrainz Picard and others) when no SYLT
        frame is present, so legacy-tagged files are still recognised.

        Returns:
            LRC lyric text, or None if no lyric frame is present.
        """
        from .lrc_handler import generate_lrc

        if self._tags:
            for frame in self._tags.getall("SYLT"):
                if frame.type == 1:
                    lines: list[tuple[int, str]] = [
                        (int(time_ms), str(text)) for text, time_ms in frame.text
                    ]
                    return generate_lrc(lines)
            txxx = self._tags.getall("TXXX:SYNCEDLYRICS")
            if txxx and txxx[0].text:
                return str(txxx[0].text[0])
        return None

    def read_lyrics_tags(self) -> LyricsTags:
        """Read the ID3 SYLT (synced) and first USLT (plain) lyric frames.

        Falls back to ``TXXX:SYNCEDLYRICS`` when no SYLT frame is present.

        Returns:
            :class:`LyricsTags` with the SYLT lyric-frame text and the first
            USLT frame's text, or None for each absent frame.
        """
        from .lrc_handler import generate_lrc

        synced: str | None = None
        plain: str | None = None
        if self._tags:
            for frame in self._tags.getall("SYLT"):
                if frame.type == 1:
                    lines: list[tuple[int, str]] = [
                        (int(time_ms), str(text)) for text, time_ms in frame.text
                    ]
                    synced = generate_lrc(lines)
                    break
            if synced is None:
                txxx = self._tags.getall("TXXX:SYNCEDLYRICS")
                if txxx and txxx[0].text:
                    synced = str(txxx[0].text[0])
            uslt_frames = self._tags.getall("USLT")
            if uslt_frames:
                plain = str(uslt_frames[0].text)
        return LyricsTags(synced=synced, plain=plain)

    def write_plain_lyrics(self, text: str | None) -> None:
        """Embed unsynced lyrics as an ID3 USLT frame and save.

        Uses ``USLT`` with the neutral ``lang="XXX"`` and an empty
        description so players recognise the frame as plain lyrics. Any
        existing USLT frame is replaced. ``None`` removes the lyric frame.

        Args:
            text: Plain lyric text to store, or ``None`` to remove it.
        """
        from mutagen.id3 import USLT

        if text is None:
            if not self._tags:
                return
            self._tags.delall("USLT")
            self.save()
            return

        self._ensure_tags()
        self._tags.delall("USLT")
        self._tags.add(USLT(encoding=3, lang="XXX", desc="", text=text))
        self.save()

    def read_editable_tags(self) -> dict[str, str | None]:
        """Read the freeform editor fields from ID3 frames.

        Year values prefer the modern TDRC frame and fall back to legacy
        TYER. Comment values read the first COMM frame regardless of its
        language or description.

        Returns:
            Dict mapping every field in ``EDITABLE_FIELDS`` to its string
            value, or ``None`` when the field is absent.
        """
        frame_by_field: dict[str, str] = {
            "title": "TIT2",
            "artist": "TPE1",
            "album": "TALB",
            "album_artist": "TPE2",
            "track": "TRCK",
            "disc": "TPOS",
            "genre": "TCON",
        }
        result = super().read_editable_tags()
        if self._tags:
            for field, frame_id in frame_by_field.items():
                result[field] = self._read_id3_frame_text(frame_id)
            year = self._read_id3_frame_text("TDRC")
            if year is None:
                year = self._read_id3_frame_text("TYER")
            result["year"] = year
            result["comment"] = self._read_id3_comment()
        return result

    def write_editable_tag(self, field: str, value: str | None) -> None:
        """Write or clear one freeform editor field in its ID3 frame.

        Args:
            field: Canonical field name from ``EDITABLE_FIELDS``.
            value: String value to store, or ``None`` to remove the field.

        Raises:
            AudioTagError: If the field is not editable for ID3 files.
        """
        from mutagen.id3 import (
            COMM,
            TALB,
            TCON,
            TDRC,
            TIT2,
            TPE1,
            TPE2,
            TPOS,
            TRCK,
        )

        frame_by_field: dict[str, str] = {
            "title": "TIT2",
            "artist": "TPE1",
            "album": "TALB",
            "album_artist": "TPE2",
            "track": "TRCK",
            "disc": "TPOS",
            "genre": "TCON",
        }
        if field not in frame_by_field and field not in ("year", "comment"):
            raise AudioTagError(f"Unsupported editable tag field: {field}")

        self._ensure_tags()
        if field == "comment":
            self._tags.delall("COMM")
            if value is not None:
                self._tags.setall(
                    "COMM", [COMM(encoding=3, lang="XXX", desc="", text=value)]
                )
        elif field == "year":
            self._tags.delall("TDRC")
            self._tags.delall("TYER")
            if value is not None:
                self._tags.add(TDRC(encoding=3, text=[value]))
        else:
            frame_id = frame_by_field[field]
            frame_classes: dict[str, Callable[..., object]] = {
                "TIT2": TIT2,
                "TPE1": TPE1,
                "TALB": TALB,
                "TPE2": TPE2,
                "TRCK": TRCK,
                "TPOS": TPOS,
                "TCON": TCON,
            }
            frame_cls = frame_classes.get(frame_id)
            if frame_cls is None:
                raise AudioTagError(f"Unsupported ID3 frame: {frame_id}")
            self._tags.delall(frame_id)
            if value is not None:
                self._tags.add(frame_cls(encoding=3, text=[value]))
        self.save()

    _MULTI_FRAME_BY_FIELD: dict[str, str] = {
        "title": "TIT2",
        "artist": "TPE1",
        "album": "TALB",
        "album_artist": "TPE2",
        "genre": "TCON",
    }

    def read_multi_values(self, field: str) -> list[str]:
        """Read every ID3v2.4 text value stored in the field's frame.

        Args:
            field: One of ``MULTI_VALUE_FIELDS``.

        Returns:
            Values in frame/text order, or an empty list when absent.

        Raises:
            AudioTagError: If *field* is not a multi-value field.
        """
        frame_id = self._MULTI_FRAME_BY_FIELD.get(field)
        if frame_id is None or field not in MULTI_VALUE_FIELDS:
            raise AudioTagError(f"Unsupported multi-value field: {field}")
        if not self._tags:
            return []
        values: list[str] = []
        for frame in self._tags.getall(frame_id):
            for value in getattr(frame, "text", None) or []:
                values.append(str(value))
        return values

    def write_multi_values(self, field: str, values: Sequence[str] | None) -> None:
        """Write or clear one multi-value ID3v2.4 text frame and save.

        A single value delegates to :meth:`write_editable_tag`; two or more
        values update the ID3 tag to v2.4 and store the list as a
        null-separated text frame, the format's native multi-value layout.

        Args:
            field: One of ``MULTI_VALUE_FIELDS``.
            values: Values to store, or ``None`` to remove the frame.

        Raises:
            AudioTagError: If *field* is not a multi-value field.
        """
        from mutagen.id3 import (
            TALB,
            TCON,
            TIT2,
            TPE1,
            TPE2,
        )

        frame_id = self._MULTI_FRAME_BY_FIELD.get(field)
        if frame_id is None or field not in MULTI_VALUE_FIELDS:
            raise AudioTagError(f"Unsupported multi-value field: {field}")
        if values is None or len(values) == 0:
            self.write_editable_tag(field, None)
            return
        if len(values) == 1:
            self.write_editable_tag(field, str(values[0]))
            return
        frame_classes: dict[str, Callable[..., object]] = {
            "TIT2": TIT2,
            "TPE1": TPE1,
            "TALB": TALB,
            "TPE2": TPE2,
            "TCON": TCON,
        }
        self._ensure_tags()
        version = getattr(self._tags, "version", (2, 4, 0))
        if version < (2, 4, 0) and hasattr(self._tags, "update_to_v24"):
            self._tags.update_to_v24()
        self._tags.delall(frame_id)
        self._tags.add(frame_classes[frame_id](encoding=3, text=list(values)))
        self.save()

    def delete_tags(self) -> None:
        """Remove the ID3 tag container and reload the audio file."""
        if self._audio is None:
            return
        self._audio.delete()
        self.load()

    def _read_id3_frame_text(self, frame_id: str) -> str | None:
        """Read the first text value from an ID3 frame.

        Args:
            frame_id: ID3 frame identifier.

        Returns:
            The frame's first text value, or ``None`` when absent or empty.
        """
        if not self._tags:
            return None
        frames = self._tags.getall(frame_id)
        if not frames:
            return None
        try:
            text = frames[0].text
            if not text:
                return None
            return str(text[0])
        except (AttributeError, IndexError, TypeError):
            return None

    def _read_id3_comment(self) -> str | None:
        """Read the first COMM frame's text.

        Returns:
            Comment text, or ``None`` when no COMM frame has text.
        """
        if not self._tags:
            return None
        frames = self._tags.getall("COMM")
        if not frames:
            return None
        try:
            text = frames[0].text
            if not text:
                return None
            return str(text[0])
        except (AttributeError, IndexError, TypeError):
            return None

    def set_raw_tags(self, tags: Any) -> None:
        """Persist a raw mutagen tags object directly to the MP3 file.

        Reloads internal state after saving to keep it consistent.

        Args:
            tags: Mutagen tags object to save, or None (no-op).
        """
        if tags is None:
            return
        try:
            tags.save(self.path)
            # Re-load to ensure internal state is consistent
            self.load()
        except Exception:
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug("Failed to save raw MP3 tags to %s", self.path)
            raise
