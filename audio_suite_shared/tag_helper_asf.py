"""
tag_helper_asf.py — WMA / ASF tag handler.

The ``ASFHandler`` implementation for Windows Media Audio files stored in an
ASF container (``mutagen.asf.ASF``).  ASF attributes are a list of
``(name, ASFBaseAttribute)`` pairs, so lookups and deletions here are
case-insensitive across the whole list: Windows tools are not consistent about
attribute casing, and rewriting a key must never leave a duplicate behind.

The nine freeform editor fields map to the standard ASF attribute names:

===========  ==================
editable     ASF attribute
===========  ==================
title        ``Title``
artist       ``Author``
album        ``WM/AlbumTitle``
album_artist ``WM/AlbumArtist``
track        ``WM/TrackNumber``
disc         ``WM/PartOfSet``
year         ``WM/Year``
genre        ``WM/Genre``
comment      ``Description``
===========  ==================

Cover art is stored in the binary ``WM/Picture`` attribute using ASF's
picture layout: one picture-type byte (3, front cover), a little-endian
uint32 data length, UTF-16LE null-terminated MIME type, UTF-16LE
null-terminated description, then the image bytes.

Import the public surface through ``audio_suite_shared.tag_helper_base``:
this module may be the first tag-helper module imported in a fresh interpreter
(the factory imports it inside its builder, never at module level).

Changed in 3.7.0: new ASF/WMA tag handler (plan WP-7) — nine editable
fields, custom attributes, artwork, lyrics, ReplayGain and the shared
key-rule fields, with convention ``"asf"`` for the field engine.

Changed in 3.7.0: adds custom-field writes and discovery, artwork removal,
lyrics removal, and repeated ASF attributes for multi-value editing (plan
WP-7).
"""

import logging
import os
import struct
from collections.abc import Sequence
from typing import Any

from .exceptions import AudioTagError
from .tag_helper_base import _MULTI_VALUE_FIELDS as MULTI_VALUE_FIELDS
from .tag_helper_base import BaseTagHandler, LyricsTags

# Emit through the tag-helper subsystem logger: the logger name is part of
# the module's observable behaviour and matches the other handler modules.
logger = logging.getLogger("audio_suite.audio_suite_shared.tag_helper_base")

_PICTURE_KEY = "WM/Picture"

#: The nine freeform editor fields, in ``EDITABLE_FIELDS`` order, mapped to
#: their standard ASF attribute names.
_FIELD_KEYS: dict[str, str] = {
    "title": "Title",
    "artist": "Author",
    "album": "WM/AlbumTitle",
    "album_artist": "WM/AlbumArtist",
    "track": "WM/TrackNumber",
    "disc": "WM/PartOfSet",
    "year": "WM/Year",
    "genre": "WM/Genre",
    "comment": "Description",
}

_CUSTOM_GENRE_FIELDS: tuple[str, ...] = (
    "TITLEGENRE",
    "ARTISTGENRE",
    "ALBUMGENRE",
    "ALBUMARTISTGENRE",
    "GENREDERIVED",
)

_ISRC_KEYS: tuple[str, ...] = ("ISRC", "WM/ISRC")
_SYNCED_LYRICS_KEYS: tuple[str, ...] = ("WM/SyncedLyrics", "SYNCEDLYRICS")
_PLAIN_LYRICS_KEYS: tuple[str, ...] = ("WM/Lyrics", "LYRICS")

#: Standard editor fields, the remaining standard ASF Content Description
#: attributes and the handler's own legacy non-``WM/`` technical attributes
#: are never offered as user custom attributes by the Metadata Scrubber
#: checklist.  Generic keyword filters (BPM, Tempo, ReplayGain) stay in the
#: scanner; the ``WM/`` namespace is filtered separately by
#: :func:`discoverable_asf_attribute_names`.
_NON_CUSTOM_ATTRIBUTE_NAMES: frozenset[str] = frozenset(
    {
        *(key.lower() for key in _FIELD_KEYS.values()),
        "copyright",
        "rating",
        *(key.lower() for key in _ISRC_KEYS),
        *(key.lower() for key in _SYNCED_LYRICS_KEYS),
        *(key.lower() for key in _PLAIN_LYRICS_KEYS),
        "initialkey",
        "key",
        "mood",
        "energylevel",
        "energy",
        "moodconfidence",
    }
)


def discoverable_asf_attribute_names(tags: Any) -> list[str]:
    """Return custom ASF attribute names worth offering as preserve choices.

    Standard fields, ``WM/`` namespace attributes and the handler's own
    non-``WM/`` technical attributes are omitted; names are de-duplicated
    case-insensitively while keeping the first spelling seen.  Generic
    keyword filters such as BPM and ReplayGain remain the scanner's job.

    Args:
        tags: An ``ASFTags`` list of ``(name, attribute)`` pairs, or None.

    Returns:
        Custom attribute names in stored order.
    """
    names: list[str] = []
    seen: set[str] = set()
    for key, _attribute in tags or []:
        name = str(key)
        lower = name.lower()
        if (
            lower in seen
            or lower.startswith("wm/")
            or lower in _NON_CUSTOM_ATTRIBUTE_NAMES
        ):
            continue
        seen.add(lower)
        names.append(name)
    return names


def _encode_picture(jpeg_bytes: bytes) -> bytes:
    """Encode JPEG bytes in the ASF ``WM/Picture`` attribute layout.

    Args:
        jpeg_bytes: Raw JPEG image bytes.

    Returns:
        The binary attribute payload: type 3 (front cover), data length,
        UTF-16LE MIME type and description, then the image bytes.
    """
    mime = "image/jpeg".encode("utf-16-le") + b"\x00\x00"
    description = b"\x00\x00"
    return (
        bytes([3])
        + struct.pack("<I", len(jpeg_bytes))
        + mime
        + description
        + jpeg_bytes
    )


def _read_utf16z(data: bytes, offset: int) -> tuple[str, int] | None:
    """Read a UTF-16LE null-terminated string starting at *offset*.

    Args:
        data: The picture payload.
        offset: Byte offset where the UTF-16LE code units start.

    Returns:
        ``(text, next_offset)``, or None when no terminator or valid UTF-16
        is present.
    """
    end = offset
    while end + 1 < len(data):
        if data[end : end + 2] == b"\x00\x00":
            try:
                text = data[offset:end].decode("utf-16-le")
            except UnicodeDecodeError:
                return None
            return text, end + 2
        end += 2
    return None


def _decode_picture(raw: bytes) -> bytes | None:
    """Decode an ASF ``WM/Picture`` payload into raw image bytes.

    Args:
        raw: The binary attribute value.

    Returns:
        The image bytes, or None when the payload is malformed or empty.
    """
    if len(raw) < 7:
        return None
    try:
        declared_length = struct.unpack_from("<I", raw, 1)[0]
    except struct.error:
        return None
    mime = _read_utf16z(raw, 5)
    if mime is None:
        return None
    _mime_text, offset = mime
    description = _read_utf16z(raw, offset)
    if description is None:
        return None
    _description_text, offset = description
    if declared_length <= 0 or offset + declared_length > len(raw):
        return None
    return raw[offset : offset + declared_length]


class ASFHandler(BaseTagHandler):
    """Handler for WMA files using ASF attributes."""

    convention = "asf"
    supports_plain_lyrics = True
    supports_synced_lyrics = True
    supports_multi_value = True
    supports_custom_fields = True

    def load(self) -> None:
        """Load the WMA/ASF file and its ASF attribute list.

        Raises:
            AudioTagError: If the file extension is not ``.wma`` or the file is
                not a readable ASF container.
        """
        from mutagen import MutagenError
        from mutagen.asf import ASF

        ext = os.path.splitext(self.path)[1].lower()
        if ext != ".wma":
            raise AudioTagError(f"ASFHandler cannot load extension: {ext}")
        try:
            self._audio = ASF(self.path)
        except (MutagenError, OSError, ValueError) as exc:
            raise AudioTagError(
                f"Could not read ASF tags from {self.path}: {exc}"
            ) from exc
        self._tags = self._audio.tags

    def save(self) -> None:
        """Save ASF attributes back to the file."""
        if self._audio is not None:
            self._audio.save()

    def _ensure_tags(self) -> Any:
        """Return the ASF tag list, creating an empty one if necessary.

        Returns:
            The file's ``ASFTags`` list.
        """
        if self._tags is None:
            from mutagen.asf import ASFTags

            if (
                self._audio is not None
                and getattr(self._audio, "tags", None) is not None
            ):
                self._tags = self._audio.tags
            else:
                self._tags = ASFTags()
                if self._audio is not None:
                    self._audio.tags = self._tags
        return self._tags

    def _attributes(self, *names: str) -> list[Any]:
        """Return every attribute whose name matches *names* case-insensitively."""
        if self._tags is None:
            return []
        wanted = {name.lower() for name in names}
        return [value for key, value in self._tags if str(key).lower() in wanted]

    @staticmethod
    def _attribute_text(attribute: Any) -> str | None:
        """Return an attribute's text value, or None for binary/empty values."""
        value = getattr(attribute, "value", None)
        if value is None or isinstance(value, bytes):
            return None
        return str(value)

    def _read_text(self, *names: str) -> str | None:
        """Return the first text value among attributes matching *names*."""
        for attribute in self._attributes(*names):
            text = self._attribute_text(attribute)
            if text is not None:
                return text
        return None

    def _delete_attributes(self, *names: str) -> None:
        """Remove every attribute matching *names* case-insensitively."""
        if self._tags is None:
            return
        wanted = {name.lower() for name in names}
        self._tags[:] = [
            (key, value) for key, value in self._tags if str(key).lower() not in wanted
        ]

    def _write_text(self, key: str, value: str) -> None:
        """Set one text attribute and save."""
        self.set_field_key(key, value)
        self.save()

    def read_field_key(self, key: str) -> str | None:
        """Read one ASF attribute by name, case-insensitively.

        Args:
            key: ASF attribute name (for example ``WM/Genre``).

        Returns:
            The first text value, or None when absent or binary.
        """
        return self._read_text(key)

    def set_field_key(self, key: str, value: str | None) -> None:
        """Store or remove one ASF attribute, without saving.

        Args:
            key: ASF attribute name.
            value: Text to store, or None to remove every matching attribute.
        """
        from mutagen.asf import ASFUnicodeAttribute

        tags = self._ensure_tags()
        self._delete_attributes(key)
        if value is not None:
            tags[key] = ASFUnicodeAttribute(str(value))

    def read_bpm(self) -> int | None:
        """Read BPM from ``WM/BeatsPerMinute`` (fallback ``BPM``).

        Returns:
            Integer BPM, or None if absent or unparseable.
        """
        raw = self._read_text("WM/BeatsPerMinute", "BPM")
        if raw is not None:
            try:
                return int(float(raw))
            except ValueError:
                pass
        return None

    def write_bpm(self, bpm: int) -> None:
        """Write BPM to ``WM/BeatsPerMinute`` and save.

        Args:
            bpm: Beats-per-minute value to store.
        """
        self._write_text("WM/BeatsPerMinute", str(bpm))

    def read_key(self) -> str | None:
        """Read the musical key from ``WM/InitialKey`` with legacy fallbacks.

        Returns:
            Key string, or None if absent.
        """
        return self._read_text("WM/InitialKey", "INITIALKEY", "KEY")

    def write_key(self, key: str) -> None:
        """Write the musical key to ``WM/InitialKey`` and save.

        Args:
            key: Key string to store.
        """
        self._write_text("WM/InitialKey", key)

    def read_tempo_marking(self) -> str | None:
        """Read the tempo marking from the ``TEMPO`` attribute.

        Returns:
            Tempo marking string, or None if absent.
        """
        return self._read_text("TEMPO")

    def write_tempo_marking(self, marking: str) -> None:
        """Write the tempo marking to the ``TEMPO`` attribute and save.

        Args:
            marking: Tempo label string to store.
        """
        self._write_text("TEMPO", marking)

    def read_genre(self) -> str | None:
        """Read the genre from ``WM/Genre``.

        Returns:
            Genre string, or None if absent.
        """
        return self._read_text("WM/Genre")

    def write_genre(self, genre: str) -> None:
        """Write the genre to ``WM/Genre`` and save.

        Args:
            genre: Genre string to store.
        """
        self._write_text("WM/Genre", genre)

    def read_mood(self) -> str | None:
        """Read the mood from ``WM/Mood`` (fallback ``MOOD``).

        Returns:
            Mood string, or None if absent.
        """
        return self._read_text("WM/Mood", "MOOD")

    def write_mood(self, mood: str) -> None:
        """Write the mood to ``WM/Mood`` and save.

        Args:
            mood: Mood string to store.
        """
        self._write_text("WM/Mood", mood)

    def write_mood_confidence(self, confidence: str) -> None:
        """Write the mood confidence to ``MOODCONFIDENCE`` and save.

        Args:
            confidence: Confidence value string (e.g. ``'0.87'``).
        """
        self._write_text("MOODCONFIDENCE", confidence)

    def read_energy(self) -> str | None:
        """Read the energy level from ``ENERGYLEVEL`` (fallback ``ENERGY``).

        Returns:
            Energy level string (e.g. ``'5'``), or None if absent.
        """
        return self._read_text("ENERGYLEVEL", "ENERGY")

    def write_energy(self, energy: str) -> None:
        """Write the energy level to ``ENERGYLEVEL`` and save.

        Args:
            energy: Energy band string (e.g. ``'5'``).
        """
        self._write_text("ENERGYLEVEL", str(energy))

    def embed_artwork(self, jpeg_bytes: bytes) -> None:
        """Embed JPEG cover art as the ``WM/Picture`` attribute.

        Replaces any existing ``WM/Picture`` attribute before saving.

        Args:
            jpeg_bytes: Raw JPEG image bytes.
        """
        from mutagen.asf import ASFByteArrayAttribute

        tags = self._ensure_tags()
        self._delete_attributes(_PICTURE_KEY)
        tags[_PICTURE_KEY] = ASFByteArrayAttribute(_encode_picture(jpeg_bytes))
        self.save()

    def extract_artwork(self) -> bytes | None:
        """Extract raw picture bytes from the first valid ``WM/Picture``.

        Returns:
            Raw image bytes, or None when no valid cover art is present.
        """
        for key, attribute in self._tags or []:
            if str(key).lower() != _PICTURE_KEY.lower():
                continue
            raw = getattr(attribute, "value", None)
            if not isinstance(raw, bytes):
                continue
            data = _decode_picture(raw)
            if data is not None:
                return data
        return None

    def has_artwork(self) -> bool:
        """Return True if a ``WM/Picture`` attribute is present.

        Returns:
            True when the file carries a picture attribute.
        """
        if self._tags is None:
            return False
        return any(str(key).lower() == _PICTURE_KEY.lower() for key, _ in self._tags)

    def remove_artwork(self) -> None:
        """Remove every ``WM/Picture`` attribute and save when present."""
        if not self.has_artwork():
            return
        self._delete_attributes(_PICTURE_KEY)
        self.save()

    def read_custom_genre_fields(self) -> dict[str, str | None]:
        """Read suite-specific custom genre fields from ASF attributes.

        Returns:
            Dict mapping canonical field names to values or None.
        """
        return {field: self._read_text(field) for field in _CUSTOM_GENRE_FIELDS}

    def write_genre_sync_result(self, genre: str, derived_value: str) -> None:
        """Write ``WM/Genre`` and ``GENREDERIVED`` and save.

        Args:
            genre: Genre string to store.
            derived_value: Value for the ``GENREDERIVED`` attribute.
        """
        self.set_field_key("WM/Genre", genre)
        self.set_field_key("GENREDERIVED", derived_value)
        self.save()

    def write_album_genre_result(
        self, album_genre: str, derived_marker: str = "Y"
    ) -> None:
        """Write ``ALBUMGENRE`` and ``ALBUMDERIVED`` and save.

        Args:
            album_genre: Consolidated, semicolon-separated genre string.
            derived_marker: Value for ``ALBUMDERIVED``. Defaults to ``"Y"``.
        """
        self.set_field_key("ALBUMGENRE", album_genre)
        self.set_field_key("ALBUMDERIVED", derived_marker)
        self.save()

    def read_artist_album(self) -> tuple[str, str]:
        """Read ``Author`` and ``WM/AlbumTitle``.

        Returns:
            Two-tuple ``(artist, album)``, defaulting to ``'Unknown'``.
        """
        return self._read_text("Author") or "Unknown", (
            self._read_text("WM/AlbumTitle") or "Unknown"
        )

    def read_artist_title(self) -> tuple[str, str]:
        """Read ``Author`` and ``Title``.

        Returns:
            Two-tuple ``(artist, title)``, defaulting to ``'Unknown'``.
        """
        return self._read_text("Author") or "Unknown", (
            self._read_text("Title") or "Unknown"
        )

    def read_album_artist(self) -> str | None:
        """Read the album artist from ``WM/AlbumArtist``.

        Returns:
            Album artist string, or None if absent.
        """
        return self._read_text("WM/AlbumArtist")

    def read_custom_field(self, name: str) -> str | None:
        """Read one arbitrary ASF text attribute by name, case-insensitively.

        Args:
            name: Attribute name, e.g. ``'MUSICBRAINZ_ALBUMID'``.

        Returns:
            The first text value, or None if absent or binary.
        """
        return self._read_text(name)

    def read_custom_fields(self) -> dict[str, str]:
        """Return discoverable custom ASF attributes with their first value.

        Uses the same filter as the Metadata Scrubber checklist: standard ASF
        fields, the ``WM/`` namespace and the handler's technical attributes
        are not custom fields.

        Returns:
            Attribute name -> first text value, in stored order.
        """
        found: dict[str, str] = {}
        for name in discoverable_asf_attribute_names(self._tags):
            value = self._read_text(name)
            if value is not None:
                found[name] = value
        return found

    def write_custom_field(self, name: str, value: str | None) -> None:
        """Write or remove one custom ASF attribute and save.

        Args:
            name: Attribute name.
            value: Value to store, or ``None`` to remove every matching
                attribute case-insensitively.
        """
        cleaned = name.strip()
        if not cleaned:
            raise AudioTagError("A custom field needs a name")
        if value is None and self._tags is None:
            return
        self.set_field_key(cleaned, value)
        self.save()

    def read_isrcs(self) -> tuple[str, ...]:
        """Read ISRCs stored in ``ISRC`` or ``WM/ISRC`` attributes.

        Returns:
            Every non-empty ISRC, deduplicated, in stored order.
        """
        found: list[str] = []
        for attribute in self._attributes(*_ISRC_KEYS):
            text = self._attribute_text(attribute)
            if text is None:
                continue
            cleaned = text.strip()
            if cleaned and cleaned not in found:
                found.append(cleaned)
        return tuple(found)

    def read_disc_number(self) -> str | None:
        """Read the disc number from ``WM/PartOfSet``.

        Returns:
            The disc number string, or None if absent.
        """
        return self._read_text("WM/PartOfSet")

    def read_replaygain(self) -> tuple[str | None, str | None]:
        """Read ReplayGain gains from the suite's ASF attributes.

        Returns:
            Two-tuple ``(track_gain, album_gain)``, or None for each absent
            value.
        """
        return self._read_text("REPLAYGAIN_TRACK_GAIN"), self._read_text(
            "REPLAYGAIN_ALBUM_GAIN"
        )

    def read_synced_lyrics(self) -> str | None:
        """Return synced lyric text, falling back to plain lyrics.

        Returns:
            LRC lyric text, or None if no lyric attribute is present.
        """
        return self._read_text(*_SYNCED_LYRICS_KEYS, *_PLAIN_LYRICS_KEYS)

    def read_lyrics_tags(self) -> LyricsTags:
        """Read the synced and plain lyric attributes independently.

        Returns:
            :class:`LyricsTags` with each lyric slot, or None per slot.
        """
        return LyricsTags(
            synced=self._read_text(*_SYNCED_LYRICS_KEYS),
            plain=self._read_text(*_PLAIN_LYRICS_KEYS),
        )

    def _delete_text_if_present(self, *names: str) -> None:
        """Remove matching attributes and save only when one existed."""
        if self._tags is None:
            return
        before = len(self._tags)
        self._delete_attributes(*names)
        if len(self._tags) != before:
            self.save()

    def write_synced_lyrics(self, lrc_text: str | None) -> None:
        """Write LRC text to ``WM/SyncedLyrics`` and save.

        Plain lyrics stored in ``WM/Lyrics`` are left untouched so both
        coexist. ``None`` removes the synced attributes.

        Args:
            lrc_text: LRC lyrics text to store verbatim, or ``None`` to remove.
        """
        if lrc_text is None:
            self._delete_text_if_present(*_SYNCED_LYRICS_KEYS)
            return
        self._write_text("WM/SyncedLyrics", lrc_text)

    def write_plain_lyrics(self, text: str | None) -> None:
        """Write plain lyrics to ``WM/Lyrics`` and save.

        Synced lyrics stored in ``WM/SyncedLyrics`` are left untouched so both
        can coexist. ``None`` removes the plain attributes.

        Args:
            text: Plain lyric text to store, or ``None`` to remove it.
        """
        if text is None:
            self._delete_text_if_present(*_PLAIN_LYRICS_KEYS)
            return
        self._write_text("WM/Lyrics", text)

    def read_editable_tags(self) -> dict[str, str | None]:
        """Read the freeform editor fields from ASF attributes.

        Returns:
            Dict mapping every field in ``EDITABLE_FIELDS`` to its string
            value, or ``None`` when the attribute is absent.
        """
        result = super().read_editable_tags()
        for field, key in _FIELD_KEYS.items():
            result[field] = self._read_text(key)
        return result

    def write_editable_tag(self, field: str, value: str | None) -> None:
        """Write or clear one freeform editor field in an ASF attribute.

        Args:
            field: Canonical field name from ``EDITABLE_FIELDS``.
            value: String value to store, or ``None`` to remove the field.

        Raises:
            AudioTagError: If the field is not editable for ASF files.
        """
        key = _FIELD_KEYS.get(field)
        if key is None:
            raise AudioTagError(f"Unsupported editable tag field: {field}")
        self.set_field_key(key, value)
        self.save()

    _MULTI_KEYS_BY_FIELD: dict[str, str] = {
        "title": "Title",
        "artist": "Author",
        "album": "WM/AlbumTitle",
        "album_artist": "WM/AlbumArtist",
        "genre": "WM/Genre",
    }

    def read_multi_values(self, field: str) -> list[str]:
        """Read every repeated ASF attribute value for the field.

        Args:
            field: One of ``MULTI_VALUE_FIELDS``.

        Returns:
            Values in stored attribute order, or an empty list when absent.

        Raises:
            AudioTagError: If *field* is not a multi-value field.
        """
        key = self._MULTI_KEYS_BY_FIELD.get(field)
        if key is None or field not in MULTI_VALUE_FIELDS:
            raise AudioTagError(f"Unsupported multi-value field: {field}")
        values: list[str] = []
        for attribute in self._attributes(key):
            text = self._attribute_text(attribute)
            if text is not None:
                values.append(text)
        return values

    def write_multi_values(self, field: str, values: Sequence[str] | None) -> None:
        """Write or clear repeated ASF attributes for one field and save.

        Args:
            field: One of ``MULTI_VALUE_FIELDS``.
            values: Values to store, or ``None`` to remove the field.

        Raises:
            AudioTagError: If *field* is not a multi-value field.
        """
        key = self._MULTI_KEYS_BY_FIELD.get(field)
        if key is None or field not in MULTI_VALUE_FIELDS:
            raise AudioTagError(f"Unsupported multi-value field: {field}")
        if values is None or len(values) == 0:
            self.write_editable_tag(field, None)
            return
        if len(values) == 1:
            self.write_editable_tag(field, str(values[0]))
            return
        tags = self._ensure_tags()
        self._delete_attributes(key)
        tags[key] = [str(value) for value in values]
        self.save()

    def delete_tags(self) -> None:
        """Remove all ASF attributes and reload the audio file."""
        if self._audio is None:
            return
        self._audio.delete()
        self.load()

    def set_raw_tags(self, tags: Any) -> None:
        """Persist a raw ASFTags object to the file.

        Args:
            tags: ASFTags object to save, or None (no-op).
        """
        if tags is None:
            return
        try:
            if self._audio is not None:
                self._audio.tags = tags
            self._tags = tags
            self.save()
        except Exception:
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug("Failed to save raw ASF tags to %s", self.path)
            raise
