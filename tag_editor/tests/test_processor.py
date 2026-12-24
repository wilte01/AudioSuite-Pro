"""Tests for tag_editor.core.processor.

Changed in 2.2.1: covers the processor's ``run_*`` entry points and the
cooperative stop (maintenance item U5) — the load walk's per-file progress and
skipped/error counts, the apply run's per-file counting and per-edit report
lines, and a stop that ends the walk after the file it is reading.

Changed in 3.5.1: a stop set before ``scan_directory`` starts is kept and ends
the walk at once.

Changed in 3.7.0: the scan mocks target ``read_editor_fields`` because the
load walk reads the extended Tag Editor field list (plan WP-7 stage 2).

Changed in 3.8.0: covers the optional page stream of ``run_scan`` used by the
Tag Editor's quick read and in-place scan (D51).
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from mutagen.flac import FLAC
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4
from mutagen.oggvorbis import OggVorbis
from pydub import AudioSegment

from audio_suite_shared.batch_undo import list_recent_batches, revert_batch_by_id
from audio_suite_shared.exceptions import (
    AudioDirectoryError,
    AudioSuiteError,
    user_message_for,
)
from audio_suite_shared.run_stop import clear_stop, request_stop
from tag_editor.core.processor import (
    FieldEdit,
    TagEditorProcessor,
    TagRow,
    build_bulk_edits,
    normalize_bulk_operation,
    normalize_case_mode,
    normalize_field,
    summarize_results,
    validate_field_value,
)


def _silent(duration_ms: int = 100) -> AudioSegment:
    return AudioSegment.silent(duration=duration_ms)


@pytest.fixture
def mp3_file(tmp_path: Path) -> Path:
    path = tmp_path / "track.mp3"
    _silent().export(str(path), format="mp3")
    return path


@pytest.fixture
def flac_file(tmp_path: Path) -> Path:
    path = tmp_path / "track.flac"
    _silent().export(str(path), format="flac")
    return path


@pytest.fixture
def ogg_file(tmp_path: Path) -> Path:
    path = tmp_path / "track.ogg"
    _silent().export(str(path), format="ogg")
    return path


@pytest.fixture
def m4a_file(tmp_path: Path) -> Path:
    path = tmp_path / "track.m4a"
    _silent().export(str(path), format="mp4")
    return path


class TestFieldValidation:
    def test_normalize_field_accepts_display_spacing(self) -> None:
        assert normalize_field(" Album Artist ") == "album_artist"

    def test_normalize_field_rejects_unknown(self) -> None:
        with pytest.raises(AudioSuiteError, match="Unsupported tag field"):
            normalize_field("picture")

    def test_none_clears_field(self) -> None:
        assert validate_field_value("title", None) is None

    def test_empty_string_is_blank_not_clear(self) -> None:
        assert validate_field_value("comment", "") == ""

    def test_unicode_text_is_preserved(self) -> None:
        value = "Café — naïve & <tag>"
        assert validate_field_value("title", value) == value

    def test_multiline_comment_is_valid(self) -> None:
        value = "line one\nline two\r\nline three"
        assert validate_field_value("comment", value) == value

    def test_control_character_is_rejected(self) -> None:
        with pytest.raises(AudioSuiteError, match="control characters"):
            validate_field_value("title", "bad\x00value")

    def test_over_length_value_is_rejected(self) -> None:
        with pytest.raises(AudioSuiteError, match="4096"):
            validate_field_value("comment", "x" * 4097)

    def test_track_accepts_number_and_total(self) -> None:
        assert validate_field_value("track", "3") == "3"
        assert validate_field_value("track", "3/12") == "3/12"

    def test_track_rejects_zero(self) -> None:
        with pytest.raises(AudioSuiteError, match="Track"):
            validate_field_value("track", "0")

    def test_track_rejects_total_below_track(self) -> None:
        with pytest.raises(AudioSuiteError, match="total"):
            validate_field_value("track", "5/4")

    def test_year_accepts_year_and_iso_date(self) -> None:
        assert validate_field_value("year", "1999") == "1999"
        assert validate_field_value("year", "1999-06-15") == "1999-06-15"

    def test_year_rejects_partial_date(self) -> None:
        with pytest.raises(AudioSuiteError, match="Year"):
            validate_field_value("year", "199")


class TestBulkOperationValidation:
    def test_operation_labels_normalize(self) -> None:
        assert normalize_bulk_operation(" Set Blank ") == "set_blank"
        assert normalize_bulk_operation("swap_fields") == "swap_fields"

    def test_unknown_operation_rejected(self) -> None:
        with pytest.raises(AudioSuiteError, match="Unsupported bulk operation"):
            normalize_bulk_operation("explode")

    def test_case_mode_labels_normalize(self) -> None:
        assert normalize_case_mode(" Title Case ") == "title"
        assert normalize_case_mode("upper") == "upper"
        assert normalize_case_mode("lower") == "lower"

    def test_unknown_case_mode_rejected(self) -> None:
        with pytest.raises(AudioSuiteError, match="Unsupported case mode"):
            normalize_case_mode("sideways")


class TestBuildBulkEdits:
    def _row(self, tmp_path: Path, **values: str | None) -> TagRow:
        return TagRow(path=tmp_path / "track.mp3", values=dict(values))

    def test_set_blank_and_clear_generate_distinct_values(self, tmp_path: Path) -> None:
        row = self._row(tmp_path, genre="Rock")
        blank = build_bulk_edits([row], "Set Blank", "Genre")
        clear = build_bulk_edits([row], "Clear Field", "Genre")
        assert blank == [FieldEdit(row.path, "genre", "")]
        assert clear == [FieldEdit(row.path, "genre", None)]

    def test_swap_generates_two_edits(self, tmp_path: Path) -> None:
        row = self._row(tmp_path, title="Title", artist="Artist")
        edits = build_bulk_edits([row], "Swap Fields", "Title", second_field="Artist")
        assert edits == [
            FieldEdit(row.path, "title", "Artist"),
            FieldEdit(row.path, "artist", "Title"),
        ]

    def test_swap_omits_equal_values(self, tmp_path: Path) -> None:
        row = self._row(tmp_path, title="Same", artist="Same")
        assert (
            build_bulk_edits([row], "Swap Fields", "Title", second_field="Artist") == []
        )

    def test_swap_requires_second_field(self, tmp_path: Path) -> None:
        row = self._row(tmp_path, title="Title")
        with pytest.raises(AudioSuiteError, match="second field"):
            build_bulk_edits([row], "Swap Fields", "Title")

    def test_swap_rejects_same_field(self, tmp_path: Path) -> None:
        row = self._row(tmp_path, title="Title")
        with pytest.raises(AudioSuiteError, match="two different fields"):
            build_bulk_edits([row], "Swap Fields", "Title", second_field="Title")

    @pytest.mark.parametrize(
        ("mode", "expected"),
        [
            ("Title Case", "Hello World"),
            ("Upper Case", "HELLO WORLD"),
            ("Lower Case", "hello world"),
        ],
    )
    def test_case_convert_modes(self, tmp_path: Path, mode: str, expected: str) -> None:
        row = self._row(tmp_path, title="hello WORLD")
        edits = build_bulk_edits([row], "Case Convert", "Title", case_mode=mode)
        assert edits == [FieldEdit(row.path, "title", expected)]

    def test_case_convert_omits_empty_and_unchanged(self, tmp_path: Path) -> None:
        empty = self._row(tmp_path, title="")
        unchanged = self._row(tmp_path / "other.mp3", title="Already Title")
        assert (
            build_bulk_edits(
                [empty, unchanged], "Case Convert", "Title", case_mode="Title Case"
            )
            == []
        )

    def test_txxx_rule_normalizes_bare_slashes(self, tmp_path: Path) -> None:
        row = self._row(tmp_path, genre="Rock/Pop")
        edits = build_bulk_edits([row], "Normalize Slashes (TXXX Rule)", "Genre")
        assert edits == [FieldEdit(row.path, "genre", "Rock; Pop")]

    def test_txxx_rule_preserves_space_slash_space(self, tmp_path: Path) -> None:
        row = self._row(tmp_path, genre="Rock / Pop")
        assert build_bulk_edits([row], "Normalize Slashes (TXXX Rule)", "Genre") == []

    def test_txxx_rule_rejects_track_and_year(self, tmp_path: Path) -> None:
        row = self._row(tmp_path, track="3/12")
        with pytest.raises(AudioSuiteError, match="text fields"):
            build_bulk_edits([row], "Normalize Slashes (TXXX Rule)", "Track")

    def test_error_rows_are_skipped(self, tmp_path: Path) -> None:
        row = TagRow(path=tmp_path / "broken.mp3", values={}, error="unreadable")
        assert build_bulk_edits([row], "Set Blank", "Genre") == []


class TestScanDirectory:
    def test_rejects_missing_directory(self, tmp_path: Path) -> None:
        with pytest.raises(AudioDirectoryError):
            TagEditorProcessor().scan_directory(tmp_path / "missing")

    def test_loads_supported_files_recursively(self, tmp_path: Path) -> None:
        subdirectory = tmp_path / "artist"
        subdirectory.mkdir()
        (subdirectory / "a.mp3").touch()
        (subdirectory / "b.flac").touch()
        (tmp_path / "notes.txt").touch()

        with patch(
            "tag_editor.core.processor.read_editor_fields",
            return_value={field: None for field in ("title", "artist")},
        ) as reader:
            rows = TagEditorProcessor().scan_directory(tmp_path)

        assert reader.call_count == 2
        assert [row.path.name for row in rows] == ["a.mp3", "b.flac"]

    def test_read_error_becomes_row_error(self, tmp_path: Path) -> None:
        (tmp_path / "broken.mp3").touch()
        with patch(
            "tag_editor.core.processor.read_editor_fields",
            side_effect=AudioSuiteError("cannot read"),
        ):
            rows = TagEditorProcessor().scan_directory(tmp_path)
        assert rows[0].error is not None

    def test_progress_callback_receives_loaded_count(self, tmp_path: Path) -> None:
        (tmp_path / "a.mp3").touch()
        (tmp_path / "b.flac").touch()
        callback = MagicMock()
        with patch("tag_editor.core.processor.read_editor_fields", return_value={}):
            TagEditorProcessor().scan_directory(tmp_path, progress_callback=callback)
        assert callback.call_args_list[0].args == ("a.mp3", 1)
        assert callback.call_args_list[1].args == ("b.flac", 2)


class TestApplyEdits:
    def test_dry_run_compares_without_writing(self, tmp_path: Path) -> None:
        path = tmp_path / "track.mp3"
        with (
            patch(
                "tag_editor.core.processor.read_editable_tags",
                return_value={"title": "Old"},
            ),
            patch("tag_editor.core.processor.write_editable_tag") as writer,
        ):
            results = TagEditorProcessor().apply_edits(
                [FieldEdit(path, "title", "New")], dry_run=True
            )
        writer.assert_not_called()
        assert results[0].changed is True
        assert results[0].written is False
        assert summarize_results(results).changed == 1

    def test_live_write_uses_shared_writer(self, tmp_path: Path) -> None:
        path = tmp_path / "track.mp3"
        with (
            patch(
                "tag_editor.core.processor.read_editable_tags",
                return_value={"title": "Old"},
            ),
            patch("tag_editor.core.processor.write_editable_tag") as writer,
        ):
            results = TagEditorProcessor().apply_edits(
                [FieldEdit(path, "title", "New")]
            )
        writer.assert_called_once_with(str(path), "title", "New")
        assert results[0].written is True

    def test_unchanged_value_is_not_written(self, tmp_path: Path) -> None:
        path = tmp_path / "track.mp3"
        with (
            patch(
                "tag_editor.core.processor.read_editable_tags",
                return_value={"title": "Same"},
            ),
            patch("tag_editor.core.processor.write_editable_tag") as writer,
        ):
            results = TagEditorProcessor().apply_edits(
                [FieldEdit(path, "title", "Same")]
            )
        writer.assert_not_called()
        assert results[0].changed is False

    def test_invalid_value_raises_before_writes(self, tmp_path: Path) -> None:
        path = tmp_path / "track.mp3"
        with patch("tag_editor.core.processor.write_editable_tag") as writer:
            with pytest.raises(AudioSuiteError, match="Year"):
                TagEditorProcessor().apply_edits([FieldEdit(path, "year", "20")])
        writer.assert_not_called()

    def test_writer_failure_is_reported_per_file(self, tmp_path: Path) -> None:
        path = tmp_path / "track.mp3"
        with (
            patch(
                "tag_editor.core.processor.read_editable_tags",
                return_value={"title": "Old"},
            ),
            patch(
                "tag_editor.core.processor.write_editable_tag",
                side_effect=AudioSuiteError("write refused"),
            ),
        ):
            results = TagEditorProcessor().apply_edits(
                [FieldEdit(path, "title", "New")]
            )
        assert results[0].error == user_message_for(AudioSuiteError("write refused"))
        assert results[0].written is False


class TestRealAudioRoundTrip:
    pytestmark = pytest.mark.integration

    def _latest_tag_editor_batch(self) -> str:
        batches = list_recent_batches(limit=20)
        return next(
            batch.batch_id
            for batch in batches
            if batch.tool_name == "tag_editor" and batch.record_count > 0
        )

    def test_mp3_title_round_trip_and_undo(self, mp3_file: Path) -> None:
        results = TagEditorProcessor().apply_edits(
            [FieldEdit(mp3_file, "title", "New Title")]
        )
        assert results[0].written is True
        audio = MP3(str(mp3_file))
        assert str(audio.tags["TIT2"].text[0]) == "New Title"

        revert_batch_by_id(self._latest_tag_editor_batch())
        restored = MP3(str(mp3_file))
        assert restored.tags is None or restored.tags.get("TIT2") is None

    def test_flac_comment_write_and_clear(self, flac_file: Path) -> None:
        TagEditorProcessor().apply_edits(
            [FieldEdit(flac_file, "comment", "First comment")]
        )
        assert FLAC(str(flac_file))["comment"][0] == "First comment"

        TagEditorProcessor().apply_edits([FieldEdit(flac_file, "comment", None)])
        assert "comment" not in FLAC(str(flac_file))

    def test_ogg_track_and_year_round_trip(self, ogg_file: Path) -> None:
        TagEditorProcessor().apply_edits(
            [
                FieldEdit(ogg_file, "track", "7/12"),
                FieldEdit(ogg_file, "year", "1984"),
            ]
        )
        audio = OggVorbis(str(ogg_file))
        assert audio["tracknumber"][0] == "7/12"
        assert audio["date"][0] == "1984"

    def test_mp4_track_tuple_round_trip(self, m4a_file: Path) -> None:
        TagEditorProcessor().apply_edits([FieldEdit(m4a_file, "track", "3/12")])
        audio = MP4(str(m4a_file))
        assert audio.tags["trkn"] == [(3, 12)]

    def test_dry_run_leaves_real_file_untouched(self, mp3_file: Path) -> None:
        results = TagEditorProcessor().apply_edits(
            [FieldEdit(mp3_file, "title", "Preview Only")], dry_run=True
        )
        assert results[0].changed is True
        assert MP3(str(mp3_file)).tags is None or "TIT2" not in MP3(str(mp3_file)).tags

    def test_tagless_mp3_undo_removes_created_tags(self, mp3_file: Path) -> None:
        MP3(str(mp3_file)).delete()
        TagEditorProcessor().apply_edits([FieldEdit(mp3_file, "artist", "Undo Me")])
        assert str(MP3(str(mp3_file)).tags["TPE1"].text[0]) == "Undo Me"

        revert_batch_by_id(self._latest_tag_editor_batch())
        assert MP3(str(mp3_file)).tags is None

    def test_tagless_flac_undo_removes_created_comments(self, flac_file: Path) -> None:
        FLAC(str(flac_file)).delete()
        TagEditorProcessor().apply_edits([FieldEdit(flac_file, "album", "Undo Album")])
        assert FLAC(str(flac_file))["album"][0] == "Undo Album"

        revert_batch_by_id(self._latest_tag_editor_batch())
        assert FLAC(str(flac_file)).tags is None

    def test_bulk_set_blank_then_clear_genre(self, flac_file: Path) -> None:
        processor = TagEditorProcessor()
        processor.apply_edits([FieldEdit(flac_file, "genre", "Rock")])
        row = processor.refresh_file(flac_file)

        processor.apply_bulk([row], "Set Blank", "Genre")
        assert FLAC(str(flac_file))["genre"][0] == ""

        row = processor.refresh_file(flac_file)
        processor.apply_bulk([row], "Clear Field", "Genre")
        assert "genre" not in FLAC(str(flac_file))

    def test_bulk_swap_and_undo(self, mp3_file: Path) -> None:
        processor = TagEditorProcessor()
        processor.apply_edits(
            [
                FieldEdit(mp3_file, "title", "Original Title"),
                FieldEdit(mp3_file, "artist", "Original Artist"),
            ]
        )
        row = processor.refresh_file(mp3_file)
        processor.apply_bulk([row], "Swap Fields", "Title", second_field="Artist")

        audio = MP3(str(mp3_file))
        assert str(audio.tags["TIT2"].text[0]) == "Original Artist"
        assert str(audio.tags["TPE1"].text[0]) == "Original Title"

        revert_batch_by_id(self._latest_tag_editor_batch())
        restored = MP3(str(mp3_file))
        assert str(restored.tags["TIT2"].text[0]) == "Original Title"
        assert str(restored.tags["TPE1"].text[0]) == "Original Artist"

    def test_bulk_case_convert(self, flac_file: Path) -> None:
        processor = TagEditorProcessor()
        processor.apply_edits([FieldEdit(flac_file, "title", "hello WORLD")])
        row = processor.refresh_file(flac_file)
        processor.apply_bulk([row], "Case Convert", "Title", case_mode="Title Case")
        assert FLAC(str(flac_file))["title"][0] == "Hello World"

    def test_bulk_txxx_rule(self, mp3_file: Path) -> None:
        processor = TagEditorProcessor()
        processor.apply_edits([FieldEdit(mp3_file, "genre", "Rock/Pop")])
        row = processor.refresh_file(mp3_file)
        processor.apply_bulk([row], "Normalize Slashes (TXXX Rule)", "Genre")
        audio = MP3(str(mp3_file))
        assert str(audio.tags["TCON"].text[0]) == "Rock; Pop"


class TestRunScan:
    """The load walk's ``run_*`` entry point owns the three GUI callbacks."""

    def test_progress_counts_every_visited_file(self, tmp_path: Path) -> None:
        from tag_editor.core.processor import run_scan

        (tmp_path / "a.mp3").touch()
        (tmp_path / "notes.txt").touch()
        progress: list[dict[str, object]] = []
        complete: list[dict[str, object]] = []

        with patch("tag_editor.core.processor.read_editor_fields", return_value={}):
            run_scan(
                str(tmp_path),
                on_progress=lambda **kw: progress.append(kw),
                on_complete=lambda **kw: complete.append(kw),
                on_error=lambda message: pytest.fail(message),
            )

        assert [p["processed"] for p in progress] == [1, 2]
        assert progress[-1]["skipped"] == 1
        assert progress[-1]["display_text"] == "notes.txt (unsupported format)"
        assert complete[0]["total"] == 2
        assert len(complete[0]["rows"]) == 1

    def test_an_unreadable_file_is_an_error_row(self, tmp_path: Path) -> None:
        from tag_editor.core.processor import run_scan

        (tmp_path / "broken.mp3").touch()
        complete: list[dict[str, object]] = []

        with patch(
            "tag_editor.core.processor.read_editor_fields",
            side_effect=AudioSuiteError("cannot read"),
        ):
            run_scan(
                str(tmp_path),
                on_progress=lambda **kw: None,
                on_complete=lambda **kw: complete.append(kw),
                on_error=lambda message: pytest.fail(message),
            )

        rows = complete[0]["rows"]
        assert isinstance(rows, list)
        assert rows[0].error is not None
        assert complete[0]["errors"] == 1

    def test_a_missing_directory_is_reported_once(self, tmp_path: Path) -> None:
        from tag_editor.core.processor import run_scan

        errors: list[str] = []
        run_scan(
            str(tmp_path / "missing"),
            on_progress=lambda **kw: None,
            on_complete=lambda **kw: pytest.fail("the walk cannot complete"),
            on_error=errors.append,
        )

        assert len(errors) == 1
        assert errors[0]


class TestRunApply:
    """Each apply run reports per file and logs per edit."""

    def test_dry_run_logs_would_write_lines(self, tmp_path: Path) -> None:
        from tag_editor.core.processor import run_apply

        path = tmp_path / "a.mp3"
        path.touch()
        complete: list[dict[str, object]] = []
        with patch(
            "tag_editor.core.processor.read_editable_tags",
            return_value={"title": "Old"},
        ):
            run_apply(
                [FieldEdit(path, "title", "New")],
                is_dry_run=True,
                on_progress=lambda **kw: None,
                on_complete=lambda **kw: complete.append(kw),
                on_error=lambda message: pytest.fail(message),
            )

        assert complete[0]["total"] == 1
        assert complete[0]["changed"] == 1
        assert complete[0]["written"] == 0
        assert complete[0]["log_entries"] == [
            "[WOULD WRITE] a.mp3: title 'Old' -> 'New'\n"
        ]

    def test_unchanged_edits_are_skipped_not_errors(self, tmp_path: Path) -> None:
        from tag_editor.core.processor import run_apply

        path = tmp_path / "a.mp3"
        path.touch()
        complete: list[dict[str, object]] = []
        with patch(
            "tag_editor.core.processor.read_editable_tags",
            return_value={"title": "Same"},
        ):
            run_apply(
                [FieldEdit(path, "title", "Same")],
                is_dry_run=True,
                on_progress=lambda **kw: None,
                on_complete=lambda **kw: complete.append(kw),
                on_error=lambda message: pytest.fail(message),
            )

        assert complete[0]["skipped"] == 1
        assert complete[0]["errors"] == 0
        assert complete[0]["changed"] == 0
        assert complete[0]["log_entries"] == [
            "[UNCHANGED] a.mp3: title is already 'Same'\n"
        ]

    def test_counts_are_per_file_not_per_edit(self, tmp_path: Path) -> None:
        from tag_editor.core.processor import run_apply

        first = tmp_path / "a.mp3"
        second = tmp_path / "b.mp3"
        first.touch()
        second.touch()
        progress: list[dict[str, object]] = []
        with patch(
            "tag_editor.core.processor.read_editable_tags",
            return_value={"title": "Old", "artist": "Old"},
        ):
            run_apply(
                [
                    FieldEdit(first, "title", "New"),
                    FieldEdit(first, "artist", "New"),
                    FieldEdit(second, "title", "New"),
                ],
                is_dry_run=True,
                on_progress=lambda **kw: progress.append(kw),
                on_complete=lambda **kw: None,
                on_error=lambda message: pytest.fail(message),
            )

        assert [p["processed"] for p in progress] == [1, 2]
        assert progress[0]["total"] == 2
        assert progress[0]["display_text"].startswith("a.mp3: would write title")

    def test_a_failed_write_is_counted_and_logged(self, tmp_path: Path) -> None:
        from tag_editor.core.processor import run_apply

        path = tmp_path / "a.mp3"
        path.touch()
        complete: list[dict[str, object]] = []
        with (
            patch(
                "tag_editor.core.processor.read_editable_tags",
                return_value={"title": "Old"},
            ),
            patch(
                "tag_editor.core.processor.write_editable_tag",
                side_effect=OSError("disk full"),
            ),
        ):
            run_apply(
                [FieldEdit(path, "title", "New")],
                is_dry_run=False,
                on_progress=lambda **kw: None,
                on_complete=lambda **kw: complete.append(kw),
                on_error=lambda message: pytest.fail(message),
            )

        assert complete[0]["errors"] == 1
        line = complete[0]["log_entries"][0]
        assert isinstance(line, str)
        assert line.startswith("[FAILED]")


class TestStop:
    def test_stop_ends_the_walk_after_the_current_file(self, tmp_path: Path) -> None:
        (tmp_path / "a.mp3").touch()
        (tmp_path / "b.mp3").touch()
        processor = TagEditorProcessor()

        def _stop(_filename: str, _loaded: int) -> None:
            processor.stop()

        with patch("tag_editor.core.processor.read_editor_fields", return_value={}):
            rows = processor.scan_directory(tmp_path, progress_callback=_stop)

        assert len(rows) == 1

    def test_the_shared_stop_ends_the_write_after_the_edit_in_hand(
        self, tmp_path: Path
    ) -> None:
        """Changed in 3.3.1: the shell's Stop ends the field-write loop."""
        from tag_editor.core.processor import run_apply

        first = tmp_path / "a.mp3"
        second = tmp_path / "b.mp3"
        first.touch()
        second.touch()
        written: list[str] = []

        def _write(path: str, field: str, value: str) -> None:
            written.append(path)
            request_stop()

        complete: list[dict[str, object]] = []
        try:
            with (
                patch(
                    "tag_editor.core.processor.read_editable_tags",
                    return_value={"title": "Old"},
                ),
                patch(
                    "tag_editor.core.processor.write_editable_tag",
                    side_effect=_write,
                ),
            ):
                run_apply(
                    [
                        FieldEdit(first, "title", "New"),
                        FieldEdit(second, "title", "New"),
                    ],
                    is_dry_run=False,
                    on_progress=lambda **kw: None,
                    on_complete=lambda **kw: complete.append(kw),
                    on_error=lambda message: pytest.fail(message),
                )
        finally:
            clear_stop()

        assert written == [str(first)]
        entries = complete[0]["log_entries"]
        assert "STOPPED: 1 file(s) not started." in entries

    def test_a_stop_set_before_scan_directory_is_not_lost(self, tmp_path: Path) -> None:
        """Changed in 3.5.1: the scan keeps a stop requested before it starts."""
        (tmp_path / "a.mp3").touch()
        processor = TagEditorProcessor()
        processor.stop()

        with patch("tag_editor.core.processor.read_editor_fields", return_value={}):
            rows = processor.scan_directory(tmp_path)

        assert rows == []


# Changed in 3.4.0: the load walk honours the shell's shared Stop signal.
class TestSharedStopSignal:
    def test_shared_stop_ends_the_load_walk(self, tmp_path: Path) -> None:
        from tag_editor.core.processor import run_scan

        (tmp_path / "a.mp3").touch()
        (tmp_path / "b.mp3").touch()
        processor = TagEditorProcessor()
        complete: list[dict[str, object]] = []

        def _stop(*_args, **_kwargs) -> None:
            request_stop()

        try:
            with patch("tag_editor.core.processor.read_editor_fields", return_value={}):
                run_scan(
                    str(tmp_path),
                    on_progress=_stop,
                    on_complete=lambda **kw: complete.append(kw),
                    on_error=lambda message: pytest.fail(message),
                    processor=processor,
                )
        finally:
            clear_stop()

        assert complete[0]["processed"] == 1
        assert len(complete[0]["rows"]) == 1

    def test_a_stop_set_before_the_scan_starts_is_not_lost(
        self, tmp_path: Path
    ) -> None:
        from tag_editor.core.processor import run_scan

        (tmp_path / "a.mp3").touch()
        processor = TagEditorProcessor()
        processor.stop()
        complete: list[dict[str, object]] = []

        with patch("tag_editor.core.processor.read_editable_tags", return_value={}):
            run_scan(
                str(tmp_path),
                on_progress=lambda **_kw: None,
                on_complete=lambda **kw: complete.append(kw),
                on_error=lambda message: pytest.fail(message),
                processor=processor,
            )

        assert complete[0]["processed"] == 0
        assert complete[0]["rows"] == []


class TestScanPages:
    """Changed in 3.8.0: ``run_scan`` streams loaded rows in pages (D51)."""

    def test_pages_stream_before_completion_without_changing_the_payload(
        self, tmp_path: Path
    ) -> None:
        from tag_editor.core.processor import run_scan

        for name in ("a.mp3", "b.mp3", "c.mp3", "notes.txt"):
            (tmp_path / name).write_bytes(b"x")
        events: list[str] = []
        pages: list[dict[str, object]] = []
        complete: list[dict[str, object]] = []

        def _page(**kwargs: object) -> None:
            events.append("page")
            pages.append(kwargs)

        def _complete(**kwargs: object) -> None:
            events.append("complete")
            complete.append(kwargs)

        with patch(
            "tag_editor.core.processor.read_editor_fields",
            side_effect=lambda path: {"title": Path(path).stem},
        ):
            run_scan(
                str(tmp_path),
                on_progress=lambda **_kw: None,
                on_complete=_complete,
                on_error=lambda message: pytest.fail(message),
                on_page=_page,
                page_size=2,
            )

        assert [len(page["rows"]) for page in pages] == [2, 1]
        assert [page["processed"] for page in pages] == [2, 4]
        assert all(page["total"] == 4 for page in pages)
        assert events == ["page", "page", "complete"]
        payload = complete[0]
        assert [row.path.name for row in payload["rows"]] == [
            "a.mp3",
            "b.mp3",
            "c.mp3",
        ]
        assert payload["processed"] == 4
        assert payload["skipped"] == 1
        assert payload["errors"] == 0

    def test_default_page_size_is_25(self, tmp_path: Path) -> None:
        from tag_editor.core.processor import SCAN_PAGE_SIZE, run_scan

        assert SCAN_PAGE_SIZE == 25
        for index in range(26):
            (tmp_path / f"{index:02d}.mp3").write_bytes(b"x")
        pages: list[int] = []

        def _page(rows: list[object], **_kw: object) -> None:
            pages.append(len(rows))

        with patch("tag_editor.core.processor.read_editor_fields", return_value={}):
            run_scan(
                str(tmp_path),
                on_progress=lambda **_kw: None,
                on_complete=lambda **_kw: None,
                on_error=lambda message: pytest.fail(message),
                on_page=_page,
            )

        assert pages == [25, 1]

    def test_a_stopped_scan_flushes_its_last_partial_page(self, tmp_path: Path) -> None:
        from tag_editor.core.processor import run_scan

        for name in ("a.mp3", "b.mp3", "c.mp3"):
            (tmp_path / name).write_bytes(b"x")
        processor = TagEditorProcessor()
        pages: list[int] = []

        def _page(rows: list[object], **_kw: object) -> None:
            pages.append(len(rows))

        def _stop(*_args: object, **_kwargs: object) -> None:
            processor.stop()

        with patch("tag_editor.core.processor.read_editor_fields", return_value={}):
            run_scan(
                str(tmp_path),
                on_progress=_stop,
                on_complete=lambda **_kw: None,
                on_error=lambda message: pytest.fail(message),
                processor=processor,
                on_page=_page,
                page_size=25,
            )

        assert pages == [1]
