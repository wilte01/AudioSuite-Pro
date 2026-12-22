"""
test_tag_equality_across_tools.py — two tools, one tag layer, same bytes' worth.

The Tag Editor and the Tag Field Updater write the same fields through
different doors: the editor calls ``write_editable_tag`` per field, the updater
parses a filename and calls the same layer through ``apply_filename_fields``.
Before the one tag layer they also carried their own idea of what a genre slash
means, and only a cross-tool test can see a divergence like that — each tool's
own suite happily agrees with itself.

So each case writes the *same* edit into two copies of one source file, through
the two tools' own entry points, and then compares what mutagen reads back: the
canonical fields, and the raw containers atom by atom.  Decoded values are
compared, not file bytes: two writers legitimately differ in atom ordering and
padding, and a byte comparison would fail for the wrong reason.

The refusal half is the same argument one level down: a container with no tag
writer (``.aac``) must be refused by both tools with the same message, or one of
them is quietly writing somewhere it should not.

Changed in 2.4.2: new — plan WP-6 (C-M2), the cross-tool equality lock.

Changed in 3.7.0: WMA/ASF joins the equal-write containers, MP4 writes all nine
fields (the stale ``disc`` exception is gone), and raw ``.aac`` takes over the
refusal test (plan WP-7).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import mutagen
import pytest
from pydub import AudioSegment

from audio_suite_shared.exceptions import AudioFormatError, user_message_for
from audio_suite_shared.tag_field_engine import TagFieldEngine
from audio_suite_shared.tag_helper_reader import read_editable_tags
from tag_editor.core.processor import FieldEdit, TagEditorProcessor
from tag_field_updater.core.processor import TagProcessor

#: The editable fields, with values a filename pattern can carry (no separators).
EDITS: dict[str, str] = {
    "title": "Title",
    "artist": "Artist",
    "album": "Album",
    "album_artist": "Album Artist",
    "track": "3",
    "disc": "2",
    "year": "2020",
    "genre": "Rock; Pop",
    "comment": "A note",
}

#: Order the pattern and the filename name the fields in.
_ORDER: tuple[str, ...] = (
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

#: ``~~`` is the separator because a tag value may contain " - " but not this.
_SEPARATOR = "~~"

#: Fields a container's tag layer does not carry.  Every tag-writable
#: container now carries all nine editable fields, so the map stays empty as
#: a declaration point rather than an exemption list.
_UNSUPPORTED: dict[str, tuple[str, ...]] = {}

_EXPORTERS: dict[str, str] = {
    ".mp3": "mp3",
    ".flac": "flac",
    ".m4a": "ipod",
    ".wav": "wav",
    ".wma": "asf",
}

CONTAINERS = [".mp3", ".flac", ".m4a", ".wav", ".wma"]


def _asf_pcm(path: Path) -> bytes:
    """Decode a real WMA to raw PCM for before/after comparison."""
    return AudioSegment.from_file(str(path), format="asf").raw_data


def _fields(extension: str) -> dict[str, str]:
    """The edits this container's tag layer can carry, in pattern order."""
    skipped = _UNSUPPORTED.get(extension, ())
    return {name: EDITS[name] for name in _ORDER if name not in skipped}


def _pattern(extension: str) -> str:
    """The filename pattern for this container's fields."""
    return _SEPARATOR.join(f"%{name}%" for name in _fields(extension))


def _filename(extension: str) -> str:
    """The filename that carries this container's field values."""
    return _SEPARATOR.join(_fields(extension).values())


def _source(tmp_path: Path, extension: str) -> Path:
    """Build the untagged source file both tools will edit.

    Args:
        tmp_path: Directory to write into.
        extension: Container extension, dotted.

    Returns:
        The source path.

    Raises:
        pytest.skip.Exception: When this host has no encoder for the container.
    """
    path = tmp_path / f"source{extension}"
    try:
        kwargs = (
            {"parameters": ["-c:a", "wmav2", "-b:a", "192k"]}
            if extension == ".wma"
            else {}
        )
        AudioSegment.silent(duration=200).export(
            str(path), format=_EXPORTERS[extension], **kwargs
        )
    except Exception as exc:  # pragma: no cover - host without the encoder
        pytest.skip(
            f"this host cannot encode {extension} ({type(exc).__name__}); "
            "the other containers still cover the equal-write contract"
        )
    return path


def _raw_view(path: Path) -> dict[str, str]:
    """Render the container's tags as comparable text, whatever the convention.

    Args:
        path: The audio file.

    Returns:
        One comparable mapping per container.
    """
    audio = mutagen.File(str(path))
    assert audio is not None
    extension = path.suffix.lower()
    view: dict[str, str] = {}
    if audio.tags is None:
        return view
    if extension in (".mp3", ".wav"):
        for frame in audio.tags.values():
            key = getattr(frame, "FrameID", type(frame).__name__)
            desc = getattr(frame, "desc", "")
            view[f"{key}:{desc}" if desc else key] = str(frame)
        return view
    if extension == ".wma":
        for key, attribute in audio.tags:
            view[str(key)] = str(getattr(attribute, "value", attribute))
        return view
    for key, values in audio.tags.items():
        renamed = str(key)
        if renamed.startswith("----:com.apple.iTunes:"):
            # MP4 freeforms keep their payload as bytes; render them as text so
            # both writers are compared on what a reader would see.
            renamed = renamed[len("----:com.apple.iTunes:") :]
        view[renamed] = "|".join(
            value.decode("utf-8", "replace") if isinstance(value, bytes) else str(value)
            for value in values
        )
    return view


@pytest.mark.parametrize("extension", CONTAINERS)
class TestBothToolsWriteTheSameTags:
    """The same edit through each tool, compared after reload."""

    def test_editable_fields_are_equal(self, tmp_path: Path, extension: str) -> None:
        """Every supported field in, identical fields out, per container."""
        source = _source(tmp_path, extension)
        editor_copy = tmp_path / f"editor{extension}"
        updater_copy = tmp_path / f"{_filename(extension)}{extension}"
        shutil.copyfile(source, editor_copy)
        shutil.copyfile(source, updater_copy)
        before_pcm = _asf_pcm(source) if extension == ".wma" else None

        edits = _fields(extension)
        results = TagEditorProcessor().apply_edits(
            [FieldEdit(editor_copy, name, value) for name, value in edits.items()]
        )
        assert [result.error for result in results] == [None] * len(edits), (
            f"the editor failed on {extension}: "
            f"{[result.error for result in results if result.error]}"
        )

        updater = TagProcessor(patterns=(_pattern(extension),))
        outcome = updater.process_file(updater_copy)
        assert outcome.error is None, (
            f"the updater failed on {extension}: {outcome.error}"
        )
        assert outcome.updated is True, f"the updater wrote nothing on {extension}"

        editor_tags = read_editable_tags(str(editor_copy))
        updater_tags = read_editable_tags(str(updater_copy))
        assert editor_tags == updater_tags, (
            "the two tools read back different tags for the same edit"
        )
        assert {name: editor_tags.get(name) for name in edits} == edits
        if before_pcm is not None:
            assert _asf_pcm(editor_copy) == before_pcm
            assert _asf_pcm(updater_copy) == before_pcm

    def test_the_raw_containers_are_equal(self, tmp_path: Path, extension: str) -> None:
        """Not just the canonical view: the atoms themselves agree.

        A divergent frame id (``TYER`` against ``TDRC``) would pass a canonical
        comparison and still leave two libraries that no other tool reads the
        same way.
        """
        source = _source(tmp_path, extension)
        editor_copy = tmp_path / f"editor{extension}"
        updater_copy = tmp_path / f"{_filename(extension)}{extension}"
        shutil.copyfile(source, editor_copy)
        shutil.copyfile(source, updater_copy)
        before_pcm = _asf_pcm(source) if extension == ".wma" else None
        edits = _fields(extension)
        TagEditorProcessor().apply_edits(
            [FieldEdit(editor_copy, name, value) for name, value in edits.items()]
        )
        TagProcessor(patterns=(_pattern(extension),)).process_file(updater_copy)

        editor_view = _raw_view(editor_copy)
        updater_view = _raw_view(updater_copy)

        assert editor_view, f"the editor wrote no tags on {extension}"
        assert editor_view == updater_view
        if before_pcm is not None:
            assert _asf_pcm(editor_copy) == before_pcm
            assert _asf_pcm(updater_copy) == before_pcm


class TestTheRefusalIsTheSame:
    """A container neither tool can tag is refused identically."""

    def test_aac_is_refused_with_the_standard_message(self, tmp_path: Path) -> None:
        """Raw ``.aac`` has no tag writer, so the layer refuses it.

        The Tag Editor goes through the handler factory; the Tag Field Updater
        never offers raw AAC to its rule (its scan list holds taggable
        containers only), so its refusal is checked on the shared field engine
        directly.  Both report the same mapped error, and neither touches the
        bytes.  Refusal happens at the format table before decoding, so
        non-audio bytes are enough for this lock.
        """
        source = tmp_path / "refused.aac"
        source.write_bytes(b"not really aac")
        editor_copy = tmp_path / "editor.aac"
        shutil.copyfile(source, editor_copy)

        editor_results = TagEditorProcessor().apply_edits(
            [FieldEdit(editor_copy, "title", "Title")]
        )
        with pytest.raises(
            AudioFormatError, match=r"Unsupported format: \.aac"
        ) as caught:
            TagFieldEngine(source)

        assert "AAC carries no tag writer" in str(caught.value)
        assert editor_results[0].error, "the editor reported no error for .aac"
        assert user_message_for(caught.value) == editor_results[0].error
        assert source.read_bytes() == b"not really aac"
        assert editor_copy.read_bytes() == b"not really aac"
