"""WP-7 stage 2: extended Tag Editor fields, custom fields and multi-value.

Changed in 3.7.0: new — real-file round trips for disc, artwork, plain and
synced lyrics, custom fields and multi-value lists across MP3, FLAC, OGG,
Opus, M4A, WMA and APEv2; CSV, Copy Fields, CLI and frozen nine-field locks.

Changed in 3.8.0: adds real libopus tests for the read-only ReplayGain grid
summary converting R128 gains and falling back to legacy ReplayGain comments
(plan WP-11).
"""

from __future__ import annotations

import csv
import shutil
from pathlib import Path

import pytest
from click.testing import CliRunner
from pydub import AudioSegment

from audio_suite_shared import asx_stub, tag_templates
from audio_suite_shared.exceptions import AudioSuiteError, AudioTagError
from audio_suite_shared.tag_field_engine import (
    ARTWORK_FIELD,
    EXTENDED_EDITOR_FIELDS,
    PLAIN_LYRICS_FIELD,
    SYNCED_LYRICS_FIELD,
    TagFieldEngine,
    encode_artwork_data_uri,
    join_multi_values,
    split_multi_values,
)
from audio_suite_shared.tag_handler_factory import TagHandlerFactory
from audio_suite_shared.tag_helper import EDITABLE_FIELDS
from tag_editor.cli import tag_edit_cli
from tag_editor.core.csv_io import build_import_plan, export_csv
from tag_editor.core.processor import (
    FIELD_LABELS,
    FieldEdit,
    TagEditorProcessor,
    TagRow,
    build_bulk_edits,
    normalize_field,
    validate_field_value,
)

pytestmark = pytest.mark.integration

_TINY_JPEG = (
    b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
)
_LRC = "[00:01.00]Hello\n[00:02.50]World"
_DATA_DIR = Path(__file__).resolve().parents[1] / "tests" / "data"

# extension, pydub format, supports synced lyrics, APEv2 fixture
_CONTAINERS: tuple[tuple[str, str, bool, bool], ...] = (
    ("mp3", "mp3", True, False),
    ("flac", "flac", True, False),
    ("ogg", "ogg", True, False),
    ("opus", "opus", True, False),
    ("m4a", "mp4", False, False),
    ("wma", "asf", True, False),
    ("wv", "wv", True, True),
)


def _make_audio(tmp_path: Path, extension: str, fmt: str, ape: bool) -> Path:
    """Create a real silent audio file for one container."""
    path = tmp_path / f"track.{extension}"
    if ape:
        source = _DATA_DIR / "silence-44-s.wv"
        if not source.is_file():  # pragma: no cover - committed fixture
            pytest.skip("committed APEv2 fixture missing")
        shutil.copyfile(source, path)
        return path
    if fmt == "asf":
        AudioSegment.silent(duration=250).export(
            str(path),
            format="asf",
            parameters=["-c:a", "wmav2", "-b:a", "192k"],
        )
    else:
        AudioSegment.silent(duration=250).export(str(path), format=fmt)
    return path


def _pcm(path: Path) -> bytes:
    """Decode to raw PCM so tag writes cannot hide audio changes."""
    return AudioSegment.from_file(str(path)).raw_data


def _flac_audio_frames(path: Path) -> bytes:
    """Return FLAC audio frame bytes after the metadata blocks."""
    data = path.read_bytes()
    assert data[:4] == b"fLaC"
    position = 4
    last = False
    while not last:
        header = data[position]
        last = bool(header & 0x80)
        length = int.from_bytes(data[position + 1 : position + 4], "big")
        position += 4 + length
    return data[position:]


class TestFrozenNineFieldContracts:
    def test_editable_fields_stay_nine(self) -> None:
        assert EDITABLE_FIELDS == (
            "title",
            "artist",
            "album",
            "album_artist",
            "track",
            "disc",
            "year",
            "genre",
            "comment",
        )
        assert set(EXTENDED_EDITOR_FIELDS) == {
            ARTWORK_FIELD,
            PLAIN_LYRICS_FIELD,
            SYNCED_LYRICS_FIELD,
        }

    def test_asx_stub_schema_v1_stays_nine_fields(self) -> None:
        assert asx_stub.STUB_VERSION == 1
        assert asx_stub.FIELD_ORDER == EDITABLE_FIELDS

    def test_tag_editor_field_list_includes_extended_fields(self) -> None:
        for field in (*EDITABLE_FIELDS, *EXTENDED_EDITOR_FIELDS):
            assert field in FIELD_LABELS
        assert FIELD_LABELS["disc"] == "Disc"
        assert FIELD_LABELS["artwork"] == "Artwork"

    def test_grouping_helpers_round_trip_escaped_pipes(self) -> None:
        values = ("AC|DC", r"back\slash", "plain")
        assert split_multi_values(join_multi_values(values)) == values
        assert split_multi_values("One | Two") == ("One", "Two")
        assert validate_field_value("title", "One | Two") == "One | Two"
        assert validate_field_value("title", r"AC\|DC | Guest") == r"AC\|DC | Guest"

    def test_bulk_operations_stay_on_core_fields(self) -> None:
        rows = [TagRow(Path("a.flac"), {"title": "one"})]
        with pytest.raises(AudioTagError, match="nine core fields"):
            build_bulk_edits(rows, "Set Blank", "artwork")


class TestEngineExtendedRoundTrip:
    @pytest.mark.parametrize("extension,fmt,synced,ape", _CONTAINERS)
    def test_real_file_round_trip(
        self,
        tmp_path: Path,
        extension: str,
        fmt: str,
        synced: bool,
        ape: bool,
    ) -> None:
        path = _make_audio(tmp_path, extension, fmt, ape)
        jpeg = tmp_path / "cover.jpg"
        jpeg.write_bytes(_TINY_JPEG)
        before = _pcm(path)

        disc_value = "2" if extension == "m4a" else "2/3"
        engine = TagFieldEngine(str(path))
        engine.write_editor_field("disc", disc_value)
        engine.write_editor_field("title", "First | Second")
        engine.write_editor_field("artist", r"AC\|DC | Guest")
        engine.write_editor_field("custom:TEST_CUSTOM", "custom value")
        engine.write_editor_field(PLAIN_LYRICS_FIELD, "Plain line one\nPlain line two")
        if synced:
            engine.write_editor_field(SYNCED_LYRICS_FIELD, _LRC)
        engine.write_editor_field(ARTWORK_FIELD, str(jpeg))

        values = TagFieldEngine(str(path)).read_editor_fields()
        assert values["disc"] == disc_value
        assert values["title"] == "First | Second"
        assert values["artist"] == r"AC\|DC | Guest"
        assert values["custom:TEST_CUSTOM"] == "custom value"
        assert values["lyrics"] == "Plain line one\nPlain line two"
        if synced:
            assert values["synced_lyrics"] == _LRC
        else:
            assert "synced_lyrics" not in values
        assert values["artwork"] == encode_artwork_data_uri(_TINY_JPEG)

        handler = TagHandlerFactory.get_handler(str(path))
        assert handler.read_multi_values("title") == ["First", "Second"]
        assert handler.read_multi_values("artist") == ["AC|DC", "Guest"]
        assert handler.extract_artwork() == _TINY_JPEG
        assert _pcm(path) == before

        engine.write_editor_field(ARTWORK_FIELD, None)
        engine.write_editor_field(PLAIN_LYRICS_FIELD, None)
        if synced:
            engine.write_editor_field(SYNCED_LYRICS_FIELD, None)
        engine.write_editor_field("custom:TEST_CUSTOM", None)
        cleared = TagFieldEngine(str(path)).read_editor_fields()
        assert cleared["artwork"] is None
        assert cleared["lyrics"] is None
        assert "synced_lyrics" not in cleared or cleared["synced_lyrics"] is None
        assert cleared.get("custom:TEST_CUSTOM") is None
        assert cleared["title"] == "First | Second"
        assert _pcm(path) == before

    def test_synced_lyrics_refused_on_mp4(self, tmp_path: Path) -> None:
        path = _make_audio(tmp_path, "m4a", "mp4", False)
        engine = TagFieldEngine(str(path))
        assert engine.supports_editor_field(PLAIN_LYRICS_FIELD) is True
        assert engine.supports_editor_field(SYNCED_LYRICS_FIELD) is False
        with pytest.raises(AudioTagError, match="not available"):
            engine.write_editor_field(SYNCED_LYRICS_FIELD, _LRC)

    def test_mp4_mixed_case_freeform_atom_updates_and_clears(
        self, tmp_path: Path
    ) -> None:
        from mutagen.mp4 import MP4, MP4FreeForm

        path = _make_audio(tmp_path, "m4a", "mp4", False)
        tags = MP4(str(path))
        tags["----:com.apple.iTunes:MyField"] = [MP4FreeForm(b"old")]
        tags.save()
        engine = TagFieldEngine(str(path))
        assert engine.read_editor_fields()["custom:MYFIELD"] == "old"

        engine.write_editor_field("custom:MYFIELD", "new")
        stored = MP4(str(path)).tags
        matching = [
            key
            for key in stored.keys()
            if key.lower() == "----:com.apple.itunes:myfield"
        ]
        assert matching == ["----:com.apple.iTunes:MYFIELD"]
        handler = TagHandlerFactory.get_handler(str(path))
        assert handler.read_custom_field("myfield") == "new"

        engine.write_editor_field("custom:MYFIELD", None)
        stored = MP4(str(path)).tags
        assert not any(
            key.lower() == "----:com.apple.itunes:myfield" for key in stored.keys()
        )
        assert (
            TagFieldEngine(str(path)).read_editor_fields().get("custom:MYFIELD") is None
        )


class TestProcessorExtendedRoundTrip:
    @pytest.mark.parametrize("extension,fmt,synced,ape", _CONTAINERS)
    def test_processor_applies_and_refreshes_all_fields(
        self,
        tmp_path: Path,
        extension: str,
        fmt: str,
        synced: bool,
        ape: bool,
    ) -> None:
        path = _make_audio(tmp_path, extension, fmt, ape)
        jpeg = tmp_path / "cover.jpg"
        jpeg.write_bytes(_TINY_JPEG)
        before = _pcm(path)
        disc_value = "2" if extension == "m4a" else "2/3"
        edits = [
            FieldEdit(path, "Disc", disc_value),
            FieldEdit(path, "title", "One | Two"),
            FieldEdit(path, "custom:UI_CUSTOM", "ui value"),
            FieldEdit(path, "artwork", str(jpeg)),
            FieldEdit(path, "lyrics", "UI plain lyrics"),
        ]
        if synced:
            edits.append(FieldEdit(path, "synced_lyrics", _LRC))

        results = TagEditorProcessor().apply_edits(edits)
        assert [result.error for result in results] == [None] * len(edits)
        assert all(result.written for result in results)

        row = TagEditorProcessor().refresh_file(path)
        assert row.values["disc"] == disc_value
        assert row.values["title"] == "One | Two"
        assert row.values["custom:UI_CUSTOM"] == "ui value"
        assert row.values["lyrics"] == "UI plain lyrics"
        if synced:
            assert row.values["synced_lyrics"] == _LRC
        assert row.values["artwork"] == encode_artwork_data_uri(_TINY_JPEG)
        assert _pcm(path) == before

        cleared = TagEditorProcessor().apply_edits(
            [
                FieldEdit(path, "artwork", None),
            ]
        )
        assert cleared[0].written is True
        assert TagEditorProcessor().refresh_file(path).values["artwork"] is None
        assert _pcm(path) == before

    def test_processor_collapses_multi_value_to_single(self, tmp_path: Path) -> None:
        path = _make_audio(tmp_path, "mp3", "mp3", False)
        engine = TagFieldEngine(str(path))
        engine.write_editor_field("title", "First | Second")
        results = TagEditorProcessor().apply_edits([FieldEdit(path, "title", "First")])
        assert results[0].changed is True
        assert results[0].written is True
        handler = TagHandlerFactory.get_handler(str(path))
        assert handler.read_multi_values("title") == ["First"]

    def test_processor_validation_before_writes(self, tmp_path: Path) -> None:
        path = tmp_path / "track.mp3"
        path.write_bytes(b"not audio")
        with pytest.raises(AudioSuiteError, match="Artwork"):
            TagEditorProcessor().apply_edits(
                [FieldEdit(path, "artwork", "missing.jpg")]
            )
        with pytest.raises(AudioSuiteError, match="Unsupported tag field"):
            normalize_field("custom:bad:name")
        with pytest.raises(AudioSuiteError):
            TagEditorProcessor().apply_edits(
                [FieldEdit(path, "synced_lyrics", "not lrc")]
            )

    def test_unsupported_synced_edit_is_a_row_error(self, tmp_path: Path) -> None:
        path = _make_audio(tmp_path, "m4a", "mp4", False)
        results = TagEditorProcessor().apply_edits(
            [FieldEdit(path, "synced_lyrics", _LRC)]
        )
        assert results[0].error is not None
        assert "not available" in results[0].error
        assert results[0].written is False

    def test_cli_accepts_extended_field_name(self, tmp_path: Path) -> None:
        path = _make_audio(tmp_path, "mp3", "mp3", False)
        runner = CliRunner()
        result = runner.invoke(
            tag_edit_cli,
            [str(path), "--field", "disc", "--value", "3/4"],
        )
        assert result.exit_code == 0, result.output
        assert TagEditorProcessor().refresh_file(path).values["disc"] == "3/4"

        custom = runner.invoke(
            tag_edit_cli,
            [str(path), "--field", "custom:CLI_FIELD", "--value", "cli value"],
        )
        assert custom.exit_code == 0, custom.output
        values = TagEditorProcessor().refresh_file(path).values
        assert values["custom:CLI_FIELD"] == "cli value"


class TestFlacInPlaceMutation:
    def test_one_loaded_handler_persists_all_writes_in_place(
        self, tmp_path: Path
    ) -> None:
        path = _make_audio(tmp_path, "flac", "flac", False)
        frames_before = _flac_audio_frames(path)

        handler = TagHandlerFactory.get_handler(str(path))
        handler.write_editable_tag("title", "In Place")
        handler.write_editable_tag("disc", "1/2")
        handler.write_multi_values("artist", ["Main", "Guest"])
        handler.write_custom_field("test_custom", "custom value")
        handler.write_plain_lyrics("Plain FLAC lyrics")
        handler.write_synced_lyrics(_LRC)
        handler.embed_artwork(_TINY_JPEG)

        reloaded = TagFieldEngine(str(path)).read_editor_fields()
        assert reloaded["title"] == "In Place"
        assert reloaded["disc"] == "1/2"
        assert reloaded["artist"] == "Main | Guest"
        assert reloaded["custom:TEST_CUSTOM"] == "custom value"
        assert reloaded["lyrics"] == "Plain FLAC lyrics"
        assert reloaded["synced_lyrics"] == _LRC
        assert reloaded["artwork"] == encode_artwork_data_uri(_TINY_JPEG)
        assert _flac_audio_frames(path) == frames_before


class TestCsvExtended:
    def test_export_and_import_extended_and_custom_fields(self, tmp_path: Path) -> None:
        library = tmp_path / "library"
        library.mkdir()
        path = library / "track.flac"
        AudioSegment.silent(duration=200).export(str(path), format="flac")
        jpeg_path = library / "cover.jpg"
        jpeg_path.write_bytes(_TINY_JPEG)
        data_uri = encode_artwork_data_uri(_TINY_JPEG)
        row = TagRow(
            path,
            {
                "title": "One | Two",
                "disc": "2/3",
                "artwork": data_uri,
                "lyrics": "CSV lyrics",
                "synced_lyrics": _LRC,
                "custom:ALBUM_TAG": "custom csv",
            },
        )
        csv_path = tmp_path / "export.csv"
        assert export_csv([row], csv_path, library) == 1
        with open(csv_path, newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            records = list(reader)
        assert reader.fieldnames is not None
        assert "disc" in reader.fieldnames
        assert "artwork" in reader.fieldnames
        assert "custom:ALBUM_TAG" in reader.fieldnames
        assert reader.fieldnames[-1] == "custom:ALBUM_TAG"
        assert records[0]["title"] == "One | Two"
        assert records[0]["artwork"] == data_uri
        assert records[0]["synced_lyrics"] == _LRC
        assert records[0]["custom:ALBUM_TAG"] == "custom csv"

        plan = build_import_plan(csv_path, library)
        assert plan.row_errors == []
        fields = {edit.field: edit.value for edit in plan.edits}
        assert fields["title"] == "One | Two"
        assert fields["disc"] == "2/3"
        assert fields["artwork"] == data_uri
        assert fields["lyrics"] == "CSV lyrics"
        assert fields["synced_lyrics"] == _LRC
        assert fields["custom:ALBUM_TAG"] == "custom csv"

        # An image path inside the library is converted to a data URI.
        (library / "path.csv").write_text(
            "file,artwork\ntrack.flac,cover.jpg\n", encoding="utf-8"
        )
        path_plan = build_import_plan(library / "path.csv", library)
        assert path_plan.row_errors == []
        assert path_plan.edits[0].field == "artwork"
        assert path_plan.edits[0].value == data_uri

        # A path outside the library is rejected.
        (tmp_path / "outside.jpg").write_bytes(_TINY_JPEG)
        (library / "escape.csv").write_text(
            "file,artwork\ntrack.flac,../outside.jpg\n", encoding="utf-8"
        )
        escape_plan = build_import_plan(library / "escape.csv", library)
        assert escape_plan.edits == []
        assert "outside the library folder" in escape_plan.row_errors[0]

    def test_csv_import_plan_writes_real_file(self, tmp_path: Path) -> None:
        path = _make_audio(tmp_path, "mp3", "mp3", False)
        jpeg = tmp_path / "cover.jpg"
        jpeg.write_bytes(_TINY_JPEG)
        data_uri = encode_artwork_data_uri(_TINY_JPEG)
        csv_path = tmp_path / "edits.csv"
        with open(csv_path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                ["file", "title", "disc", "artwork", "lyrics", "custom:MY_FIELD"]
            )
            writer.writerow(
                [
                    "track.mp3",
                    "One | Two",
                    "1/2",
                    data_uri,
                    "CSV lyrics",
                    "csv custom",
                ]
            )
        plan = build_import_plan(csv_path, tmp_path)
        assert plan.row_errors == []
        before = _pcm(path)
        results = TagEditorProcessor().apply_edits(plan.edits)
        assert all(result.written for result in results)
        values = TagFieldEngine(str(path)).read_editor_fields()
        assert values["title"] == "One | Two"
        assert values["disc"] == "1/2"
        assert values["lyrics"] == "CSV lyrics"
        assert values["artwork"] == data_uri
        assert values["custom:MY_FIELD"] == "csv custom"
        assert _pcm(path) == before


class TestCopyFieldsExtended:
    def test_copy_extended_fields_between_flac_files(self, tmp_path: Path) -> None:
        reference = tmp_path / "ref.flac"
        target = tmp_path / "target.flac"
        for path in (reference, target):
            AudioSegment.silent(duration=200).export(str(path), format="flac")
        jpeg = tmp_path / "cover.jpg"
        jpeg.write_bytes(_TINY_JPEG)
        ref_engine = TagFieldEngine(str(reference))
        ref_engine.write_editor_field("title", "Ref One | Ref Two")
        ref_engine.write_editor_field("disc", "2/3")
        ref_engine.write_editor_field("custom:COPY_ME", "copied")
        ref_engine.write_editor_field("lyrics", "Ref lyrics")
        ref_engine.write_editor_field("synced_lyrics", _LRC)
        ref_engine.write_editor_field("artwork", str(jpeg))
        target_before = _flac_audio_frames(target)

        names = tag_templates.parse_fields(
            "title,disc,artwork,lyrics,synced_lyrics,custom:COPY_ME"
        )
        template, results = tag_templates.copy_fields(reference, [target], names)
        assert results[0].written is True
        assert results[0].error is None
        assert target_before == _flac_audio_frames(target)
        copied = TagFieldEngine(str(target)).read_editor_fields()
        assert copied["title"] == "Ref One | Ref Two"
        assert copied["disc"] == "2/3"
        assert copied["custom:COPY_ME"] == "copied"
        assert copied["lyrics"] == "Ref lyrics"
        assert copied["synced_lyrics"] == _LRC
        assert copied["artwork"] == encode_artwork_data_uri(_TINY_JPEG)

    def test_unsupported_extended_field_is_refused_for_reference(
        self, tmp_path: Path
    ) -> None:
        reference = _make_audio(tmp_path, "m4a", "mp4", False)
        TagHandlerFactory.get_handler(str(reference)).write_plain_lyrics("M4A lyrics")
        with pytest.raises(AudioTagError, match="not available"):
            tag_templates.template_from_file(reference, ["synced_lyrics"])


class TestReplayGainGridSummary:
    """The Tag Editor grid shows ReplayGain/R128 gains for Opus files (WP-11)."""

    @staticmethod
    def _write_gain(path: Path, *, tag_mode: str = "auto") -> None:
        from audio_suite_shared.tag_helper import write_replaygain

        write_replaygain(
            str(path),
            {
                "REPLAYGAIN_TRACK_GAIN": "+2.34 dB",
                "REPLAYGAIN_ALBUM_GAIN": "-1.50 dB",
                "REPLAYGAIN_TRACK_PEAK": "0.500000",
                "REPLAYGAIN_ALBUM_PEAK": "0.500000",
            },
            tag_mode=tag_mode,
        )

    def test_opus_r128_gain_is_shown_as_replaygain(self, tmp_path: Path) -> None:
        path = _make_audio(tmp_path, "opus", "opus", False)
        self._write_gain(path)

        row = TagEditorProcessor().refresh_file(path)
        assert row.values["replaygain"] == "Track +2.34 dB; Album -1.50 dB"
        assert row.values["custom:R128_TRACK_GAIN"] == "-681"
        assert row.values["custom:R128_ALBUM_GAIN"] == "-1664"

    def test_opus_legacy_replaygain_comments_fallback_in_grid(
        self, tmp_path: Path
    ) -> None:
        path = _make_audio(tmp_path, "opus", "opus", False)
        self._write_gain(path, tag_mode="replaygain")

        row = TagEditorProcessor().refresh_file(path)
        assert row.values["replaygain"] == "Track +2.34 dB; Album -1.50 dB"
        assert row.values["custom:REPLAYGAIN_TRACK_GAIN"] == "+2.34 dB"
