"""music_keys.py — shared musical-key notation helpers.

The Camelot wheel mapping lives here once so Key Detector (which writes the
``CAMELOT`` custom field), Library Stats (which exports a Camelot column and a
Rekordbox XML ``Tonality``) and every other caller use the same table.

Changed in 3.8.0: new module - the Camelot tables and ``camelot_for_key`` moved
from ``library_stats.core.playlist_export`` (WP-10).
"""

from __future__ import annotations

# ── Camelot wheel ────────────────────────────────────────────────────────────
# The wheel has twelve positions; a major key is the "B" column, its relative
# minor the "A" column.  The number is the pitch class counted from B, which is
# why C major is 8B rather than 1B.

#: Enharmonic normalisation onto the sharp spelling of each pitch class, plus
#: the theoretical spellings a hand-typed or imported tag can carry.  The
#: detector itself emits ``C, C#, D, Eb, E, F, F#, G, Ab, A, Bb, B`` (major)
#: and ``Cm, C#m, Dm, Ebm, Em, Fm, F#m, Gm, G#m, Am, Bbm, Bm`` (minor); the
#: table accepts both spellings of every pitch class so an externally tagged
#: file is not silently unmapped.
_ROOT_TO_SHARP: dict[str, str] = {
    "C": "C",
    "B#": "C",
    "C#": "C#",
    "Db": "C#",
    "D": "D",
    "D#": "D#",
    "Eb": "D#",
    "E": "E",
    "Fb": "E",
    "E#": "F",
    "F": "F",
    "F#": "F#",
    "Gb": "F#",
    "G": "G",
    "G#": "G#",
    "Ab": "G#",
    "A": "A",
    "A#": "A#",
    "Bb": "A#",
    "B": "B",
    "Cb": "B",
}

#: Sharp pitch class → Camelot major/minor code.  Major and minor are mapped
#: separately (not by one chromatic table): a minor key sits on a different
#: position from its major namesake, and Ebm is 2A while D# major is 5B.
_CAMELOT_BY_PITCH_CLASS: dict[str, tuple[str, str]] = {
    "C": ("8B", "5A"),
    "C#": ("3B", "12A"),
    "D": ("10B", "7A"),
    "D#": ("5B", "2A"),
    "E": ("12B", "9A"),
    "F": ("7B", "4A"),
    "F#": ("2B", "11A"),
    "G": ("9B", "6A"),
    "G#": ("4B", "1A"),
    "A": ("11B", "8A"),
    "A#": ("6B", "3A"),
    "B": ("1B", "10A"),
}

#: The 24 valid wheel codes, so a malformed Camelot tag is rejected rather than
#: echoed back as if it were a real position.
_VALID_CAMELOT_CODES: frozenset[str] = frozenset(
    code for pair in _CAMELOT_BY_PITCH_CLASS.values() for code in pair
)


def camelot_for_key(key: str | None) -> str | None:
    """Return the Camelot code for a musical key, or None if it has none.

    Accepts every spelling the suite writes and the two text forms
    ``"C major"``/``"A minor"``::

        camelot_for_key("C")    -> "8B"
        camelot_for_key("Am")   -> "8A"
        camelot_for_key("Eb")   -> "5B"
        camelot_for_key("D#m")  -> "2A"   (enharmonic: D# minor is Eb minor)
        camelot_for_key("")     -> None

    Args:
        key: Key string as stored in the file's tag, or None.

    Returns:
        The Camelot code (e.g. ``"8A"``), or None when the value is absent or
        not a key this table knows — including ``key_detector``'s
        ``UNKNOWN_KEY`` sentinel, which is a deliberate "no key" answer and
        must not become a plausible wheel position.
    """
    if not key:
        return None

    text = key.strip().replace("\u266d", "b").replace("\u266f", "#")
    if not text:
        return None

    mode = "major"
    for suffix in (" major", " minor", " maj", " min"):
        if text.lower().endswith(suffix):
            mode = suffix.strip()
            text = text[: -len(suffix)].strip()
            break
    else:
        # "8A"-style input is already Camelot; keep a valid code so an export
        # of an export does not lose it, but reject malformed or out-of-range
        # values instead of passing them through as a wheel position.
        if len(text) >= 2 and text[-1] in "AB" and text[:-1].isdigit():
            return text if text in _VALID_CAMELOT_CODES else None
        if len(text) >= 3 and text[-2] in "AB" and text[:-2].isdigit():
            candidate = text[-3:]
            return candidate if candidate in _VALID_CAMELOT_CODES else None
        if text.endswith("m") and len(text) > 1:
            mode = "minor"
            text = text[:-1].strip()
        elif text.endswith("M") and len(text) > 1:
            text = text[:-1].strip()

    root = text[:1].upper() + text[1:]
    pitch_class = _ROOT_TO_SHARP.get(root)
    if pitch_class is None:
        return None
    major_code, minor_code = _CAMELOT_BY_PITCH_CLASS[pitch_class]
    return major_code if mode in ("major", "maj") else minor_code
