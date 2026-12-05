"""Mood Analyzer's recursive run still writes the three mood tags.

Changed in 3.2.0: REC-2 gave Mood Analyzer the shared recursive scan, which
left the standalone Mood Analysis Batch Tagger differing only in directory
traversal - its engine imports ``mood_analyzer.core.file_processor._analyse_file``
and writes the same three tags.  ``tests/test_mood_recursion_parity.py`` ran both
shipped commands over this same tree and asserted identical tags per file before
the batch tool was retired (D-28).  With the batch command gone (D-31), this
keeps the surviving run locked to that tree, so a regression in the recursive
traversal or in the tag writes fails here rather than in a library.
"""

from __future__ import annotations

import json
import wave
from pathlib import Path

import numpy as np
from click.testing import CliRunner, Result

# Importing the CLI module executes its command decorator, which registers the
# command on the shared group the runner invokes.
import mood_analyzer.cli  # noqa: F401
from audio_suite_shared.cli_base import cli
from audio_suite_shared.tag_handler_factory import TagHandlerFactory

_SR = 22_050
_SECONDS = 3.0
_DURATION = "30"

#: Relative path -> (frequency, amplitude): two folders plus a loose root file.
_TREE: dict[str, tuple[float, float]] = {
    "alpha/01_open.wav": (220.0, 0.30),
    "alpha/02_close.wav": (330.0, 0.12),
    "beta/bass/03_deep.wav": (110.0, 0.40),
    "04_root.wav": (440.0, 0.20),
}


def _write_tree(root: Path) -> Path:
    """Write one real, decodable mono 16-bit WAV tone per ``_TREE`` entry."""
    for relative, (frequency, amplitude) in _TREE.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        times = np.arange(int(_SR * _SECONDS), dtype=np.float64) / _SR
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
    """Read mood, confidence and energy from the file the run wrote.

    A fresh handler is what a consumer sees.  There is no dedicated confidence
    reader, so it comes through the custom-field accessor - ``MOOD_CONFIDENCE``
    on the ID3-backed containers, ``MOODCONFIDENCE`` on Vorbis/APEv2.
    """
    handler = TagHandlerFactory.get_handler(str(path))
    confidence = handler.read_custom_field("MOOD_CONFIDENCE")
    if confidence is None:
        confidence = handler.read_custom_field("MOODCONFIDENCE")
    return handler.read_mood(), confidence, handler.read_energy()


def _run(runner: CliRunner, tree: Path) -> dict[str, object]:
    """Invoke the recursive analyser over *tree* and return its ``--json``."""
    result: Result = runner.invoke(
        cli,
        ["mood-analyzer", str(tree), "--recursive", "--duration", _DURATION, "--json"],
    )
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


class TestRecursiveMoodTags:
    def test_every_file_under_the_tree_is_tagged(self, tmp_path: Path) -> None:
        tree = _write_tree(tmp_path / "library")

        payload = _run(CliRunner(), tree)

        assert payload["total"] == len(_TREE)
        assert payload["skipped"] == 0
        assert payload["errors"] == 0

        for relative in _TREE:
            tags = _tags(tree / relative)
            assert None not in tags, (
                f"{relative} was not tagged by the recursive run: {tags}"
            )
