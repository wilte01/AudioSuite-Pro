"""Tests for the user-guide renderer's command line.

The renderer's exit status is what the gate and CI read, so a rebuild that
cannot draw a guide must fail rather than print ``[DONE]``: the first version of
this script collected the error, printed nothing, and exited 0, and the missing
figure only surfaced later as an ``[ERROR] ... guide artifact missing`` from the
docs-index generator.

Changed in 2.5.0: initial version, locking both exit statuses of the renderer.
Changed in 3.3.1: locks the ``Words in this guide`` closing section - the words
it picks, the everyday words it leaves out, its cap, its absence when nothing
matches, and the glossary's own page getting none.  A word a guide prints only
once, only inside a code span or a file name, or only while naming another
tool's feature is not one its reader meets, and the closing section skips it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from utilities import build_user_guides
from utilities.build_user_guides import GlossaryEntry, Guide


@pytest.fixture(name="source")
def fixture_source(tmp_path: Path) -> Path:
    """Return one guide source whose figure was never captured.

    Args:
        tmp_path: The test's temporary directory.

    Returns:
        The path of a Markdown source that references a missing image.
    """
    guide_dir = tmp_path / "audio_joiner"
    guide_dir.mkdir()
    source = guide_dir / "Audio_Joiner_User_Guide.md"
    source.write_text(
        "---\ntitle: Audio Joiner - User Guide\nsubtitle: Test source\n---\n\n"
        "## Setup Tab\n\n"
        "![The Setup tab](images/setup.png)\n",
        encoding="utf-8",
    )
    return source


def _guide(text: str, slug: str = "") -> Guide:
    """Return a one-paragraph guide that prints *text*.

    Args:
        text: The paragraph body.
        slug: The folder the guide would sit in.

    Returns:
        The parsed-equivalent guide.
    """
    return Guide(title="Test Guide", blocks=[("p", text)], slug=slug)


#: Every word here is printed twice, because a word a guide prints once is a
#: passing mention and earns no place in its closing section.
_TWO_WORDS = (
    "Draw a spectrogram before you edit. Then add dither and check the dither "
    "against the spectrogram."
)


def _paragraph_texts(guide: Guide) -> list[str]:
    """Render *guide* and return every paragraph's text.

    Args:
        guide: The guide to render.

    Returns:
        The paragraph texts, in document order.
    """
    document = build_user_guides.render_guide(guide)
    return [paragraph.text for paragraph in document.paragraphs]


class TestClosingWords:
    """A guide ends by naming the glossary words it prints."""

    def test_a_guide_lists_exactly_the_words_it_prints(self) -> None:
        """Two printed words, two entries, in alphabetical order."""
        entries = build_user_guides.glossary_entries()
        words = build_user_guides.guide_words(_guide(_TWO_WORDS), entries)

        assert [entry.key for entry in words] == ["dither", "spectrogram"]
        by_key = {entry.key: entry for entry in entries}
        assert words[0].definition == by_key["dither"].definition

    def test_the_everyday_words_are_left_out(self) -> None:
        """The album, artist and track tags are in every guide; they are not."""
        assert "album" in build_user_guides.EVERYDAY_WORDS
        assert "dither" not in build_user_guides.EVERYDAY_WORDS

        words = build_user_guides.guide_words(
            _guide("The album, artist, track, format, title and level tags.")
        )

        assert words == []

    def test_the_cap_keeps_the_words_printed_most(self) -> None:
        """A thirteenth word only wins a place by being printed more often."""
        cap = build_user_guides.MAX_GUIDE_WORDS
        base = [f"word{i}" for i in range(cap)]
        entries = [
            GlossaryEntry(f"word{i}", f"Definition {i}.", f"word{i}")
            for i in range(cap)
        ] + [GlossaryEntry("extra", "One more definition.", "extra")]
        text = " ".join(f"{word} {word}" for word in base) + " extra" * 4

        words = build_user_guides.guide_words(_guide(text), entries)
        keys = [entry.key for entry in words]

        assert len(words) == cap
        assert "extra" in keys, "the word printed most often must keep its place"
        assert keys == sorted(keys), "the kept words are listed alphabetically"
        assert "word9" not in keys, "the tie-break keeps the earlier words"
        assert len([key for key in keys if key != "extra"]) == cap - 1

    def test_a_word_printed_once_is_a_passing_mention(self) -> None:
        """`limiter` in one diagnostic note is no word the tool uses."""
        words = build_user_guides.guide_words(
            _guide("A re-encode with a heavy limiter can move the distance.")
        )

        assert [entry.key for entry in words] == []

    def test_a_file_name_is_not_a_second_mention(self) -> None:
        """`hum.wav` plus one real hum is one mention, so the word stays out."""
        name_only = build_user_guides.guide_words(
            _guide("Restore tags: C:\\Music\\hum.wav. The hum filter notches it out.")
        )
        code_only = build_user_guides.guide_words(
            _guide("The `hum` setting is off. A hum filter notches it out.")
        )
        two_uses = build_user_guides.guide_words(
            _guide(
                "Restore tags: C:\\Music\\hum.wav. The hum filter notches the hum out."
            )
        )

        assert [entry.key for entry in name_only] == []
        assert [entry.key for entry in code_only] == []
        assert [entry.key for entry in two_uses] == ["hum"]

    def test_a_borrowed_word_is_left_to_its_own_guide(self) -> None:
        """The Master Driver names the Refinery's stages; it does not use them."""
        text = "Select EQ and dynamics. Then Dynamics and EQ again."
        borrowed = build_user_guides.BORROWED_WORDS["master_driver"]

        assert "eq" in borrowed and "dynamics" in borrowed
        assert build_user_guides.guide_words(_guide(text, "master_driver")) == []
        assert [
            entry.key
            for entry in build_user_guides.guide_words(_guide(text, "audio_r"))
        ] == ["dynamics", "eq"]

    def test_every_borrowed_word_is_still_printed(self) -> None:
        """A rewrite that drops the word fails rather than leaving a stale entry."""
        sources = {path.parent.name: path for path in build_user_guides.guide_sources()}

        for slug, borrowed in build_user_guides.BORROWED_WORDS.items():
            assert slug in sources, f"{slug}: no guide source in that folder"
            guide = build_user_guides.parse_guide(
                sources[slug].read_text(encoding="utf-8"), sources[slug]
            )
            printed = build_user_guides._guide_text(guide).lower()
            for key in sorted(borrowed):
                assert key in printed, f"{slug}: no longer prints {key!r}"
                assert key not in {
                    entry.key for entry in build_user_guides.guide_words(guide)
                }, f"{slug}: {key!r} still reaches the closing section"

    def test_a_guide_with_no_glossary_word_gets_no_section(self) -> None:
        """The CLI reference may print few; the document stays as it was."""
        texts = _paragraph_texts(_guide("Press Start to begin the scan."))

        assert "Words in this guide" not in texts
        assert not any("The Glossary explains these words in full" in t for t in texts)

    def test_the_section_opens_with_the_pointer_back(self) -> None:
        """The section is a reading aid, not a second glossary: it points back."""
        texts = _paragraph_texts(_guide(_TWO_WORDS))

        assert "Words in this guide" in texts
        assert any(
            "The Glossary explains these words in full." in text for text in texts
        )
        assert any("Help > Glossary" in text for text in texts)

    def test_a_listed_word_is_bold_and_carries_its_definition(self) -> None:
        """One bullet: the bold term, then the glossary's own definition cell."""
        document = build_user_guides.render_guide(_guide(_TWO_WORDS))
        bullets = [
            paragraph
            for paragraph in document.paragraphs
            if paragraph.style.name == "List Bullet"
        ]

        assert [paragraph.runs[0].text for paragraph in bullets] == [
            "dither",
            "spectrogram",
        ]
        assert all(paragraph.runs[0].bold for paragraph in bullets)
        assert "\u2014" in bullets[0].text

    def test_the_glossary_page_gets_no_section(self) -> None:
        """The full list is the page itself; a list of itself is noise."""
        source = build_user_guides.GLOSSARY_SOURCE
        guide = build_user_guides.parse_guide(
            source.read_text(encoding="utf-8"), source
        )

        document = build_user_guides.render_guide(
            guide, source.parent, closing_words=False
        )

        texts = [paragraph.text for paragraph in document.paragraphs]
        assert "Words in this guide" not in texts


class TestMainExitStatus:
    """A failed render is a failure of the command, not a silent no-op."""

    def test_a_missing_figure_fails_the_rebuild(
        self,
        source: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """The error names the guide and the script exits non-zero."""
        monkeypatch.setattr(build_user_guides, "guide_sources", lambda: [source])

        code = build_user_guides.main([])

        captured = capsys.readouterr()
        assert code == 1
        assert "some guides could not be rebuilt" in captured.err
        assert "setup.png" in captured.err
        assert "audio_joiner" in captured.err
        assert "[OK] Audio_Joiner_User_Guide.docx" not in captured.out

    def test_a_produced_guide_exits_zero(
        self,
        source: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """A render that returns reports its artefact and succeeds."""
        monkeypatch.setattr(build_user_guides, "guide_sources", lambda: [source])
        monkeypatch.setattr(build_user_guides, "rebuild", lambda _source: None)

        code = build_user_guides.main([])

        captured = capsys.readouterr()
        assert code == 0
        assert "[OK] Audio_Joiner_User_Guide.docx" in captured.out
        assert captured.err == ""
