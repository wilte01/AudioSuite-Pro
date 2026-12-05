"""REC-5's parity proof: the analyser's recursive run and the batch tagger agree.

Changed in 3.2.0: Mood Analyzer gained the shared recursive scan (REC-2), which
leaves the standalone Mood Analysis Batch Tagger with no capability of its own -
its engine imports ``mood_analyzer.core.file_processor._analyse_file`` and
differs only in directory traversal.  Before anything is deleted, this test
drives both commands over the same multi-folder tree (copied, because each
writes tags in place and the folder run lock allows one run per folder) and
reads the three tags back off disk.

It asserts the written artefact, not the analysis object or the queue entries
the code just produced: a mood, confidence or energy that differs between the
two paths is the whole reason REC-5 needs a proof before the batch tool is
retired (AGENTS.md, *Audio correctness is release-blocking*).
"""

from __future__ import annotations

import json
import shutil
import wave
from pathlib import Path

import numpy as np
import pytest
from click.testing import CliRunner

import mood_analysis_batch_tagger.cli  # noqa: F401

# Importing each CLI module executes its @cli.command() decorator, which is what
# registers the command on the shared group the runner invokes.
import mood_analyzer.cli  # noqa: F401
from audio_suite_shared.cli_base import cli
from audio_suite_shared.tag_handler_factory import TagHandlerFactory

_SR = 22_050

#: Relative path -> (frequency, amplitude).  Three folders, four files, and a
#: loose root file: the shape a recursive run has to get right.
_TREE: dict[str, tuple[float, float]] = {
    "alpha/01_open.wav": (220.0, 0.30),
    "alpha/02_close.wav": (330.0, 0.12),
    "beta/bass/03_deep.wav": (110.0, 0.40),
    "04_root.wav": (440.0, 0.20),
}


def _write_tree(root: Path, *, seconds: float = 3.0) -> Path:
    """Write a real, decodable tree: one mono 16-bit WAV tone per entry.

    The stdlib ``wave`` writer keeps the fixture byte-reproducible (so the two
    copies really are identical) and decodable by the real analysis path.
    """
    for relative, (frequency, amplitude) in _TREE.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        frames = int(_SR * seconds)
        times = np.arange(frames, dtype=np.float64) / _SR
        samples = (
            amplitude * np.sin(2.0 * np.pi * frequency * times) * 32767.0
        ).astype("<i2")
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(_SR)
            handle.writeframes(samples.tobytes())
    return root


def _tags(path: Path) -> tuple[str | None, str | None, str | None]:
    """Read mood, confidence and energy through the suite's own readers.

    A fresh handler per call is what a consumer sees after the run: the tags
    are read from the file, never from a writer still holding its in-memory
    state.  There is no dedicated confidence reader, so it comes through the
    generic custom-field accessor - ``TXXX:MOOD_CONFIDENCE`` for the ID3-backed
    containers and ``MOODCONFIDENCE`` for Vorbis/APEv2.
    """
    handler = TagHandlerFactory.get_handler(str(path))
    confidence = handler.read_custom_field("MOOD_CONFIDENCE")
    if confidence is None:
        confidence = handler.read_custom_field("MOODCONFIDENCE")
    return handler.read_mood(), confidence, handler.read_energy()


def _payload(result: object) -> dict[str, object]:
    """Parse the command's ``--json`` document, naming the run if it failed."""
    stdout = getattr(result, "stdout", "")
    assert getattr(result, "exit_code", 1) == 0, getattr(result, "output", stdout)
    return json.loads(stdout)


class TestRecursiveMoodParity:
    def test_both_recursive_paths_write_the_same_three_tags(
        self, tmp_path: Path
    ) -> None:
        pristine = _write_tree(tmp_path / "pristine")
        analyser_tree = Path(shutil.copytree(pristine, tmp_path / "analyser"))
        batch_tree = Path(shutil.copytree(pristine, tmp_path / "batch"))
        runner = CliRunner()

        analyser = runner.invoke(
            cli,
            [
                "mood-analyzer",
                str(analyser_tree),
                "--recursive",
                "--duration",
                "30",
                "--json",
            ],
        )
        batch = runner.invoke(
            cli,
            ["mood-analysis-batch", str(batch_tree), "--duration", "30", "--json"],
        )
        analyser_payload = _payload(analyser)
        batch_payload = _payload(batch)

        expected = len(_TREE)
        assert analyser_payload["total"] == expected
        assert batch_payload["total"] == expected
        for payload in (analyser_payload, batch_payload):
            assert payload["skipped"] == 0
            assert payload["errors"] == 0

        for relative in _TREE:
            analyser_tags = _tags(analyser_tree / relative)
            batch_tags = _tags(batch_tree / relative)
            assert all(tag is not None for tag in analyser_tags), (
                f"{relative} was not tagged by the recursive analyser run: "
                f"{analyser_tags}"
            )
            assert analyser_tags == batch_tags, (
                f"{relative} differs between the two mood paths: "
                f"analyser={analyser_tags} batch={batch_tags}"
            )

    def test_the_parity_tree_is_not_tagged_before_either_run(
        self, tmp_path: Path
    ) -> None:
        """Guards the comparison above: an untagged file cannot pass by accident."""
        pristine = _write_tree(tmp_path / "pristine")
        for relative in _TREE:
            assert _tags(pristine / relative) == (None, None, None)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__]))
