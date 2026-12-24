"""Tests for the shared Camelot wheel mapping.

Changed in 3.8.0: new module - the Camelot table tests moved here from
``library_stats/tests/test_playlist_export.py`` when the mapping moved to
``audio_suite_shared.music_keys`` (WP-10).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydub import AudioSegment

from audio_suite_shared.music_keys import camelot_for_key
from audio_suite_shared.tag_helper import read_custom_field, write_custom_field

#: Every key the detector emits: 12 major spellings, then 12 minor.
DETECTOR_KEYS: list[tuple[str, str]] = [
    ("C", "8B"),
    ("C#", "3B"),
    ("D", "10B"),
    ("Eb", "5B"),
    ("E", "12B"),
    ("F", "7B"),
    ("F#", "2B"),
    ("G", "9B"),
    ("Ab", "4B"),
    ("A", "11B"),
    ("Bb", "6B"),
    ("B", "1B"),
    ("Cm", "5A"),
    ("C#m", "12A"),
    ("Dm", "7A"),
    ("Ebm", "2A"),
    ("Em", "9A"),
    ("Fm", "4A"),
    ("F#m", "11A"),
    ("Gm", "6A"),
    ("G#m", "1A"),
    ("Am", "8A"),
    ("Bbm", "3A"),
    ("Bm", "10A"),
]


class TestCamelotMapping:
    """The wheel is a pure table; every emitted spelling must land on it."""

    @pytest.mark.parametrize(("key", "code"), DETECTOR_KEYS)
    def test_every_detector_key_maps(self, key: str, code: str) -> None:
        assert camelot_for_key(key) == code

    @pytest.mark.parametrize(
        ("sharp", "flat"),
        [
            ("C#m", "Dbm"),
            ("D#", "Eb"),
            ("D#m", "Ebm"),
            ("F#", "Gb"),
            ("F#m", "Gbm"),
            ("G#", "Ab"),
            ("G#m", "Abm"),
            ("A#", "Bb"),
            ("A#m", "Bbm"),
        ],
    )
    def test_enharmonic_spellings_agree(self, sharp: str, flat: str) -> None:
        assert camelot_for_key(sharp) == camelot_for_key(flat)

    @pytest.mark.parametrize(
        ("text", "code"),
        [
            ("C major", "8B"),
            ("A minor", "8A"),
            ("Eb minor", "2A"),
            ("F# major", "2B"),
            ("Db major", "3B"),
        ],
    )
    def test_text_forms_map(self, text: str, code: str) -> None:
        assert camelot_for_key(text) == code

    @pytest.mark.parametrize(
        "value",
        [
            None,
            "",
            "   ",
            "Unknown",
            "N/A",
            "H",
            "0B",
            "13A",
            "99A",
            "8C",
            "8a",
            "08A",
            "8AA",
            "123B",
        ],
    )
    def test_unmapped_values_are_not_given_a_wheel_position(
        self, value: str | None
    ) -> None:
        """``UNKNOWN_KEY`` is a deliberate "no key" answer, not a wheel slot."""
        assert camelot_for_key(value) is None

    def test_all_twenty_four_positions_are_reachable(self) -> None:
        """Guard the guard: a table test over a short table proves nothing."""
        codes = {camelot_for_key(key) for key, _code in DETECTOR_KEYS}
        assert len(codes) == 24

    def test_an_already_camelot_value_survives_a_second_pass(self) -> None:
        assert camelot_for_key("8A") == "8A"
        assert camelot_for_key("11B") == "11B"


_FIELDS: dict[str, str] = {
    "CAMELOT": "8A",
    "KEY_CONFIDENCE": "0.93",
    "BPM_CONFIDENCE": "0.47",
}

_CONTAINERS: tuple[tuple[str, str], ...] = (
    ("mp3", "mp3"),
    ("flac", "flac"),
    ("ogg", "ogg"),
    ("opus", "opus"),
    ("m4a", "mp4"),
    ("wav", "wav"),
    ("aiff", "aiff"),
)


def _make_audio(tmp_path: Path, extension: str, fmt: str) -> Path:
    path = tmp_path / f"track.{extension}"
    AudioSegment.silent(duration=250).export(str(path), format=fmt)
    return path


@pytest.mark.parametrize(("extension", "fmt"), _CONTAINERS)
def test_music_custom_fields_round_trip(
    tmp_path: Path, extension: str, fmt: str
) -> None:
    path = _make_audio(tmp_path, extension, fmt)
    for name, value in _FIELDS.items():
        write_custom_field(str(path), name, value)

    for name, value in _FIELDS.items():
        assert read_custom_field(str(path), name) == value


def test_custom_fields_replace_and_clear(tmp_path: Path) -> None:
    path = _make_audio(tmp_path, "flac", "flac")
    write_custom_field(str(path), "CAMELOT", "8A")
    write_custom_field(str(path), "CAMELOT", "9B")
    assert read_custom_field(str(path), "CAMELOT") == "9B"
    write_custom_field(str(path), "CAMELOT", None)
    assert read_custom_field(str(path), "CAMELOT") is None
